"""Discovery configuration and transport edge cases."""

from __future__ import annotations

from unittest.mock import patch

import httpx
import pytest
from lfx_llamacpp.discovery import (
    BASE_URL_VARIABLE,
    fetch_live_llamacpp_models,
    list_model_ids,
    validate_llamacpp_credentials,
)
from openai_server import OpenAICompatibleServer


def test_list_model_ids_rejects_invalid_root() -> None:
    from lfx_llamacpp.discovery import LlamaCppEndpointError

    with pytest.raises(LlamaCppEndpointError, match="base URL"):
        list_model_ids("", None, timeout=1)


def test_list_model_ids_wraps_request_errors() -> None:
    from lfx_llamacpp.discovery import LlamaCppEndpointError

    with patch(
        "lfx_llamacpp.discovery.ssrf_safe_httpx_get",
        side_effect=httpx.RequestError(
            "boom", request=httpx.Request("GET", "http://x")
        ),
    ):
        with pytest.raises(LlamaCppEndpointError, match="Could not reach"):
            list_model_ids("http://127.0.0.1:9/v1", None, timeout=1)


def test_validator_surfaces_endpoint_failures() -> None:
    with pytest.raises(ValueError, match="Could not connect"):
        validate_llamacpp_credentials(
            "llama.cpp",
            {BASE_URL_VARIABLE: "http://127.0.0.1:1/v1"},
        )


def test_live_discovery_without_configured_base_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(BASE_URL_VARIABLE, raising=False)
    assert fetch_live_llamacpp_models(None, "llm") == []


def test_configured_values_ignore_blank_strings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(BASE_URL_VARIABLE, "   ")
    monkeypatch.setenv("LLAMACPP_API_KEY", "  ")
    assert fetch_live_llamacpp_models(None, "llm") == []


def test_variable_lookup_errors_fall_back_to_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with OpenAICompatibleServer(token="unused", model_ids=["from-env"]) as server:
        monkeypatch.setenv(BASE_URL_VARIABLE, server.base_url)
        with patch(
            "lfx_llamacpp.discovery.get_provider_variable_value",
            side_effect=RuntimeError("database unavailable"),
        ):
            models = fetch_live_llamacpp_models(None, "llm")
    assert [item["name"] for item in models] == ["from-env"]
