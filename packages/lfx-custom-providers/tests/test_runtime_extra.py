"""Fill remaining runtime and CLI gaps."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from lfx_custom_providers.cli import main
from lfx_custom_providers.registry import Registry
from lfx_custom_providers.runtime import (
    complete_chat,
    iter_sse_content,
    list_model_ids,
    validate_credentials,
)


def _runtime(path: Path, registry: Registry) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "providers": [
                    {
                        "id": item.id,
                        "canonical_name": item.canonical_name,
                        "display_name": item.display_name,
                        "base_url_variable": item.base_url_variable,
                        "api_key_variable": item.api_key_variable,
                        "tool_calling": False,
                    }
                    for item in registry.providers
                ],
            }
        ),
        encoding="utf-8",
    )


def test_runtime_response_and_chat_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_get",
        lambda *a, **k: httpx.Response(200, text="not json"),
    )
    with pytest.raises(Exception, match="JSON"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)

    def raise_request(*_a: object, **_k: object) -> None:
        raise httpx.RequestError("boom")

    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_get", raise_request
    )
    with pytest.raises(Exception, match="Could not reach"):
        list_model_ids("http://127.0.0.1:1", None, timeout=1.0)

    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("One")
    runtime = tmp_path / "runtime.json"
    _runtime(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.list_model_ids",
        lambda *a, **k: (_ for _ in ()).throw(
            __import__(
                "lfx_custom_providers.runtime", fromlist=["ProviderEndpointError"]
            ).ProviderEndpointError("bad")
        ),
    )
    with pytest.raises(ValueError):
        validate_credentials(
            provider.id,
            provider.canonical_name,
            {provider.base_url_variable: "http://127.0.0.1:1"},
        )


def test_complete_chat_status_and_payload_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_post",
        lambda *a, **k: httpx.Response(401, text=""),
    )
    with pytest.raises(ValueError, match="Authentication"):
        complete_chat("http://127.0.0.1:1", "m", [{"role": "user", "content": "x"}])

    monkeypatch.setattr(
        "lfx_custom_providers.runtime.ssrf_safe_httpx_post",
        lambda *a, **k: httpx.Response(200, json={"choices": []}),
    )
    with pytest.raises(ValueError, match="choice"):
        complete_chat("http://127.0.0.1:1", "m", [{"role": "user", "content": "x"}])

    lines = iter(["data: [DONE]"])
    assert list(iter_sse_content(lines)) == []


def test_cli_remove_yes_and_main_module(tmp_path: Path) -> None:
    config = tmp_path / "registry.json"
    main(
        [
            "--config",
            str(config),
            "add",
            "--name",
            "Go",
        ]
    )
    document = json.loads(config.read_text(encoding="utf-8"))
    provider_id = document["providers"][0]["id"]
    assert main(["--config", str(config), "remove", provider_id, "--yes"]) == 0
