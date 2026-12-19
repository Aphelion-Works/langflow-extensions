"""Separate discovery and chat for two providers, including a dead endpoint."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from lfx_custom_providers.registry import Registry
from lfx_custom_providers.runtime import complete_chat, fetch_live_models, stream_chat
from openai_server import OpenAICompatibleServer

KEY_A = "aaaaaaaaaa"
KEY_B = "bbbbbbbbbb"


def _runtime_file(path: Path, registry: Registry) -> None:
    payload = {
        "schema_version": 1,
        "providers": [
            {
                "id": item.id,
                "canonical_name": item.canonical_name,
                "display_name": item.display_name,
                "base_url_variable": item.base_url_variable,
                "api_key_variable": item.api_key_variable,
                "tool_calling": item.tool_calling,
            }
            for item in registry.providers
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_discovery_and_chat_stay_on_their_own_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    first = registry.add("Alpha")
    second = registry.add("Beta")
    runtime = tmp_path / "runtime.json"
    _runtime_file(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    monkeypatch.setenv("OPENAI_API_KEY", KEY_B)
    monkeypatch.setenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", "http://127.0.0.1")
    with (
        OpenAICompatibleServer(
            token="alpha-body", model_ids=["org/alpha"], required_token=KEY_A
        ) as alpha,
        OpenAICompatibleServer(
            token="beta-body", model_ids=["org/beta"], required_token=KEY_B
        ) as beta,
    ):
        monkeypatch.setenv(first.base_url_variable, alpha.base_url)
        monkeypatch.setenv(first.api_key_variable, KEY_A)
        monkeypatch.setenv(second.base_url_variable, beta.base_url)
        monkeypatch.setenv(second.api_key_variable, KEY_B)
        alpha_models = fetch_live_models(first.id, None)
        beta_models = fetch_live_models(second.id, None)
        assert [item["name"] for item in alpha_models] == ["org/alpha"]
        assert [item["name"] for item in beta_models] == ["org/beta"]
        assert alpha_models[0]["provider"] == first.canonical_name
        assert alpha_models[0]["tool_calling"] is False
        alpha_message = complete_chat(
            alpha.base_url,
            "org/alpha",
            [{"role": "user", "content": "hi"}],
            api_key=KEY_A,
        )
        beta_message = complete_chat(
            beta.base_url,
            "org/beta",
            [{"role": "user", "content": "hi"}],
            api_key=KEY_B,
        )
        assert alpha_message["content"] == "alpha-body"
        assert beta_message["content"] == "beta-body"
        assert alpha.requests[0].authorization == f"Bearer {KEY_A}"
        assert beta.requests[0].authorization == f"Bearer {KEY_B}"
        assert all(item.authorization != f"Bearer {KEY_B}" for item in alpha.requests)
        chunks = list(
            stream_chat(
                beta.base_url,
                "org/beta",
                [{"role": "user", "content": "hi"}],
                api_key=KEY_B,
            )
        )
        assert "".join(chunks) == "beta-body"


def test_one_dead_endpoint_does_not_hide_the_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    dead = registry.add("Dead")
    live = registry.add("Live")
    runtime = tmp_path / "runtime.json"
    _runtime_file(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    monkeypatch.delenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", raising=False)
    with OpenAICompatibleServer(token="live-body", model_ids=["kept"]) as server:
        monkeypatch.setenv(dead.base_url_variable, "http://127.0.0.1:1/v1")
        monkeypatch.setenv(live.base_url_variable, server.base_url)
        monkeypatch.delenv(dead.api_key_variable, raising=False)
        monkeypatch.delenv(live.api_key_variable, raising=False)
        assert fetch_live_models(dead.id, None) == []
        assert [item["name"] for item in fetch_live_models(live.id, None)] == ["kept"]
