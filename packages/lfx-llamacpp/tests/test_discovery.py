"""Discovery and validation against a local mock server."""

from __future__ import annotations

import pytest
from lfx_llamacpp.discovery import (
    API_KEY_VARIABLE,
    BASE_URL_VARIABLE,
    LlamaCppEndpointError,
    fetch_live_llamacpp_models,
    list_model_ids,
    validate_llamacpp_credentials,
)
from openai_server import OpenAICompatibleServer

SECRET = "llamacpp-test-key"


def test_discovery_preserves_ids_and_sends_only_the_provider_key() -> None:
    with OpenAICompatibleServer(
        token="unused",
        model_ids=["shared-model", "org/model", "shared-model"],
        required_token=SECRET,
    ) as server:
        ids = list_model_ids(server.base_url, SECRET, timeout=2)
    assert ids == ["shared-model", "org/model"]
    assert server.requests[0].authorization == f"Bearer {SECRET}"
    assert server.requests[0].path == "/v1/models"


def test_unauthenticated_discovery_sends_no_authorization_header() -> None:
    with OpenAICompatibleServer(token="unused", model_ids=["local-model"]) as server:
        ids = list_model_ids(server.base_url, None, timeout=2)
    assert ids == ["local-model"]
    assert server.requests[0].authorization is None


def test_duplicate_v1_is_not_appended() -> None:
    with OpenAICompatibleServer(token="unused") as server:
        list_model_ids(server.base_url, None, timeout=2)
    assert server.requests[0].path == "/v1/models"


def test_auth_timeout_unreachable_and_redirect_are_redacted() -> None:
    with OpenAICompatibleServer(token="unused", required_token=SECRET) as server:
        with pytest.raises(
            LlamaCppEndpointError, match="Authentication failed"
        ) as auth_error:
            list_model_ids(server.base_url, "wrong-key", timeout=2)
    assert SECRET not in str(auth_error.value)
    assert "wrong-key" not in str(auth_error.value)
    assert "echo:" not in str(auth_error.value)

    with OpenAICompatibleServer(token="unused", sleep_seconds=1) as server:
        with pytest.raises(LlamaCppEndpointError, match="timed out") as timeout_error:
            list_model_ids(server.base_url, SECRET, timeout=0.2)
    assert SECRET not in str(timeout_error.value)

    with pytest.raises(
        LlamaCppEndpointError, match="Could not connect"
    ) as connect_error:
        list_model_ids("http://127.0.0.1:1/v1", None, timeout=1)
    assert "LLAMACPP_API_KEY" not in str(connect_error.value)

    with OpenAICompatibleServer(
        token="unused", redirect_to="http://127.0.0.1:9/stolen"
    ) as server:
        with pytest.raises(LlamaCppEndpointError, match="redirect") as redirect_error:
            list_model_ids(server.base_url, SECRET, timeout=2)
    assert SECRET not in str(redirect_error.value)
    assert "stolen" not in str(redirect_error.value)


def test_malformed_json_and_http_error() -> None:
    with OpenAICompatibleServer(token="unused", models_body=b"not-json") as server:
        with pytest.raises(LlamaCppEndpointError, match="not valid JSON"):
            list_model_ids(server.base_url, None, timeout=2)
    with OpenAICompatibleServer(token="unused", status=503) as server:
        with pytest.raises(LlamaCppEndpointError, match="HTTP 503"):
            list_model_ids(server.base_url, None, timeout=2)


def test_private_lan_url_is_blocked_by_ssrf() -> None:
    with pytest.raises(LlamaCppEndpointError, match="SSRF"):
        list_model_ids("http://10.1.2.3:8080/v1", None, timeout=1)


def test_validator_reports_a_missing_model_without_the_key() -> None:
    with OpenAICompatibleServer(
        token="unused", model_ids=["present"], required_token=SECRET
    ) as server:
        validate_llamacpp_credentials(
            "llama.cpp",
            {BASE_URL_VARIABLE: server.base_url, API_KEY_VARIABLE: SECRET},
            model_name="present",
        )
        with pytest.raises(
            ValueError, match="not in the llama.cpp server model list"
        ) as missing:
            validate_llamacpp_credentials(
                "llama.cpp",
                {BASE_URL_VARIABLE: server.base_url, API_KEY_VARIABLE: SECRET},
                model_name="absent",
            )
    assert SECRET not in str(missing.value)


def test_validator_accepts_an_empty_model_list() -> None:
    with OpenAICompatibleServer(token="unused", model_ids=[]) as server:
        validate_llamacpp_credentials(
            "llama.cpp", {BASE_URL_VARIABLE: server.base_url}, model_name="later"
        )


def test_validator_requires_a_base_url() -> None:
    with pytest.raises(ValueError, match="LLAMACPP_BASE_URL"):
        validate_llamacpp_credentials("llama.cpp", {})


def test_live_discovery_ignores_embeddings_and_openai_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-env-key")
    monkeypatch.delenv(API_KEY_VARIABLE, raising=False)
    with OpenAICompatibleServer(token="unused", model_ids=["org/model"]) as server:
        monkeypatch.setenv(BASE_URL_VARIABLE, server.base_url)
        models = fetch_live_llamacpp_models(None, "llm")
        embeddings = fetch_live_llamacpp_models(None, "embeddings")
    assert embeddings == []
    assert [item["name"] for item in models] == ["org/model"]
    assert models[0]["provider"] == "llama.cpp"
    assert models[0]["tool_calling"] is True
    assert models[0]["model_type"] == "llm"
    assert server.requests[0].authorization is None
    assert "unrelated-openai-env-key" not in str(server.requests[0].authorization)


def test_live_discovery_uses_the_provider_key_not_openai(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-env-key")
    monkeypatch.setenv(API_KEY_VARIABLE, SECRET)
    monkeypatch.delenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", raising=False)
    with OpenAICompatibleServer(token="unused", required_token=SECRET) as server:
        monkeypatch.setenv(BASE_URL_VARIABLE, server.base_url)
        assert fetch_live_llamacpp_models(None, "llm") == []
        assert server.requests == []
        monkeypatch.setenv(
            "LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", "http://127.0.0.1"
        )
        models = fetch_live_llamacpp_models(None, "llm")
    assert models
    assert server.requests[0].authorization == f"Bearer {SECRET}"
    assert "unrelated-openai-env-key" not in (server.requests[0].authorization or "")


def test_discovery_degrades_when_the_server_is_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(BASE_URL_VARIABLE, "http://127.0.0.1:1/v1")
    monkeypatch.delenv(API_KEY_VARIABLE, raising=False)
    assert fetch_live_llamacpp_models(None, "llm") == []


def test_env_fallback_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    from lfx.services.variable.request_scope import (
        activate_no_env_fallback,
        reset_no_env_fallback,
    )

    monkeypatch.setenv(BASE_URL_VARIABLE, "http://127.0.0.1:9/v1")
    token = activate_no_env_fallback(disabled=True)
    try:
        assert fetch_live_llamacpp_models(None, "llm") == []
    finally:
        reset_no_env_fallback(token)
