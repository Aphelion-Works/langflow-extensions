"""Runtime branches that are not covered by the integration servers."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from lfx.utils.ssrf_protection import SSRFProtectionError
from lfx_custom_providers.registry import Registry
from lfx_custom_providers.runtime import (
    ProviderEndpointError,
    auth_header_value,
    auth_headers,
    authorization_value,
    complete_chat,
    fetch_live_models,
    iter_sse_content,
    list_model_ids,
    stream_chat,
    validate_credentials,
)


def _runtime_row(item) -> dict[str, object]:
    row: dict[str, object] = {
        "id": item.id,
        "canonical_name": item.canonical_name,
        "display_name": item.display_name,
        "base_url_variable": item.base_url_variable,
        "api_key_variable": item.api_key_variable,
        "tool_calling": False,
    }
    if item.base_url:
        row["base_url"] = item.base_url
    return row


def _write_runtime(path: Path, registry: Registry) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "providers": [
                    _runtime_row(item)
                    for item in registry.providers
                ],
            }
        ),
        encoding="utf-8",
    )


def test_fetch_live_models_short_circuits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("One")
    runtime = tmp_path / "runtime.json"
    _write_runtime(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    assert fetch_live_models(provider.id, None, model_type="embeddings") == []
    monkeypatch.delenv(provider.base_url_variable, raising=False)
    assert fetch_live_models(provider.id, None) == []


def test_authorization_value_and_iter_sse() -> None:
    assert authorization_value("key", unauthenticated=False) == "key"
    assert authorization_value(None, unauthenticated=True) == "EMPTY"
    assert authorization_value(None, unauthenticated=False) is None
    assert auth_header_value("key", "X-Api-Key") == "key"
    assert auth_headers(None, unauthenticated=True) == {"Authorization": "Bearer EMPTY"}
    lines = iter(
        [
            'data: {"choices":[{"delta":{"content":"hi"}}]}',
            "data: [DONE]",
            "noise",
            "data: not-json",
        ]
    )
    assert list(iter_sse_content(lines)) == ["hi"]


def test_list_model_ids_error_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ProviderEndpointError, match="empty"):
        list_model_ids("", "key", timeout=1.0)

    response = httpx.Response(302, text="")
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_get", lambda *a, **k: response
    )
    with pytest.raises(ProviderEndpointError, match="redirect"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)

    response = httpx.Response(401, text="")
    with pytest.raises(ProviderEndpointError, match="Authentication"):
        list_model_ids("http://127.0.0.1:1", "k", timeout=1.0)

    response = httpx.Response(500, text="")
    with pytest.raises(ProviderEndpointError, match="HTTP 500"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)

    response = httpx.Response(200, text="not-json")
    with pytest.raises(ProviderEndpointError, match="JSON"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)

    def raise_ssrf(*_a: object, **_k: object) -> None:
        raise SSRFProtectionError("blocked")

    monkeypatch.setattr("lfx_custom_providers.runtime.ssrf_safe_httpx_get", raise_ssrf)
    with pytest.raises(ProviderEndpointError, match="SSRF"):
        list_model_ids("http://127.0.0.1:1", "k", timeout=1.0)

    def raise_timeout(*_a: object, **_k: object) -> None:
        raise httpx.TimeoutException("slow")

    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_get", raise_timeout
    )
    with pytest.raises(ProviderEndpointError, match="timed out"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)

    def raise_connect(*_a: object, **_k: object) -> None:
        raise httpx.ConnectError("down")

    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_get", raise_connect
    )
    with pytest.raises(ProviderEndpointError, match="Could not connect"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)


def test_validate_credentials_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("One")
    runtime = tmp_path / "runtime.json"
    _write_runtime(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))

    with pytest.raises(ValueError, match="different provider"):
        validate_credentials(provider.id, "wrong", {})

    with pytest.raises(ValueError, match="base URL is required"):
        validate_credentials(provider.id, provider.canonical_name, {})

    registry.update_base_url(provider.id, "http://127.0.0.1:8000/v1")
    _write_runtime(runtime, registry)
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.list_model_ids", lambda *a, **k: ["only"]
    )
    validate_credentials(
        provider.id,
        provider.canonical_name,
        {},
    )
    with pytest.raises(ValueError, match="not in"):
        validate_credentials(
            provider.id,
            provider.canonical_name,
            {provider.api_key_variable: "k"},
            model_name="missing",
        )

    monkeypatch.setattr(
        "lfx_custom_providers.runtime.list_model_ids", lambda *a, **k: []
    )
    with pytest.raises(ValueError, match="returned no models"):
        validate_credentials(provider.id, provider.canonical_name, {})


def test_complete_chat_and_stream_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_post(*_a: object, **_k: object) -> None:
        raise httpx.ConnectError("down")

    monkeypatch.setattr("lfx_custom_providers.runtime.ssrf_safe_httpx_post", raise_post)
    with pytest.raises(ValueError, match="Could not connect"):
        complete_chat("http://127.0.0.1:1", "m", [{"role": "user", "content": "hi"}])

    response = httpx.Response(
        200,
        json={"choices": [{"message": {"role": "assistant", "content": "ok"}}]},
    )
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_post", lambda *a, **k: response
    )
    message = complete_chat(
        "http://127.0.0.1:1",
        "m",
        [{"role": "user", "content": "hi"}],
        temperature=0.2,
        max_tokens=10,
        tools=[{"type": "function"}],
    )
    assert message["content"] == "ok"

    bad = httpx.Response(200, text="[]")
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_post", lambda *a, **k: bad
    )
    with pytest.raises(ValueError, match="JSON object"):
        complete_chat("http://127.0.0.1:1", "m", [{"role": "user", "content": "hi"}])

    class FakeStream:
        def __enter__(self) -> FakeStream:
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        status_code = 400

        def read(self) -> None:
            return None

        def iter_lines(self) -> list[str]:
            return []

    class FakeClient:
        def __init__(self, **_k: object) -> None:
            pass

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def stream(self, *_a: object, **_k: object) -> FakeStream:
            return FakeStream()

    monkeypatch.setattr("lfx_custom_providers.runtime.httpx.Client", FakeClient)
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_protected_httpx_client_kwargs_for_url",
        lambda _url: ({}, {}),
    )
    with pytest.raises(ValueError, match="HTTP 400"):
        list(
            stream_chat("http://127.0.0.1:1", "m", [{"role": "user", "content": "hi"}])
        )


def test_runtime_record_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    missing = tmp_path / "missing.json"
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(missing))
    with pytest.raises(ProviderEndpointError, match="missing"):
        fetch_live_models("local.compat.00000000", None)

    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(bad))
    with pytest.raises(ProviderEndpointError, match="missing"):
        fetch_live_models("local.compat.00000000", None)

    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("One")
    runtime = tmp_path / "runtime.json"
    _write_runtime(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    with pytest.raises(ProviderEndpointError, match="not in the built package"):
        fetch_live_models("local.compat.deadbeef", None)

    monkeypatch.setattr(
        "lfx_custom_providers.runtime.get_provider_variable_value",
        MagicMock(side_effect=RuntimeError("boom")),
    )
    monkeypatch.delenv(provider.base_url_variable, raising=False)
    assert fetch_live_models(provider.id, None) == []
