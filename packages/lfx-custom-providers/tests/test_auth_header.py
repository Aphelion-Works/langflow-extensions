"""Configurable auth headers for provider HTTP requests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from lfx_custom_providers.cli import main as cli_main
from lfx_custom_providers.manifest import write_generated
from lfx_custom_providers.registry import Registry, RegistryError
from lfx_custom_providers.runtime import (
    auth_header_value,
    auth_headers,
    complete_chat,
    fetch_live_models,
)
from openai_server import OpenAICompatibleServer

CUSTOM_HEADER = "X-Fictional-Gateway-Key"
CUSTOM_SECRET = "gateway-secret-placeholder"


def _write_runtime(path: Path, registry: Registry) -> None:
    providers = []
    for item in registry.providers:
        row: dict[str, object] = {
            "id": item.id,
            "canonical_name": item.canonical_name,
            "display_name": item.display_name,
            "base_url_variable": item.base_url_variable,
            "api_key_variable": item.api_key_variable,
            "tool_calling": item.tool_calling,
        }
        if item.auth_header_name:
            row["auth_header_name"] = item.auth_header_name
        providers.append(row)
    path.write_text(
        json.dumps({"schema_version": 1, "providers": providers}),
        encoding="utf-8",
    )


def test_auth_header_helpers() -> None:
    assert auth_header_value("tok", None) == "Bearer tok"
    assert auth_header_value("tok", "Authorization") == "Bearer tok"
    assert auth_header_value("tok", CUSTOM_HEADER) == "tok"
    assert auth_headers("k", auth_header_name=CUSTOM_HEADER) == {
        CUSTOM_HEADER: "k"
    }
    assert auth_headers(None, unauthenticated=False) == {}


def test_registry_round_trip_and_validation(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add(
        "Vendor",
        auth_header_name=CUSTOM_HEADER,
    )
    assert provider.auth_header_name == CUSTOM_HEADER
    registry.save()
    reloaded = Registry.load(registry.path)
    assert reloaded.providers[0].auth_header_name == CUSTOM_HEADER
    exported = reloaded.export_document(include_endpoints=False)
    assert exported["providers"][0]["auth_header_name"] == CUSTOM_HEADER
    assert CUSTOM_SECRET not in json.dumps(exported)

    with pytest.raises(RegistryError, match="header name token"):
        registry.add("Bad", auth_header_name="bad header")

    registry.update_auth_header(provider.id, None)
    assert registry.providers[0].auth_header_name is None


def test_custom_header_on_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("Gateway", auth_header_name=CUSTOM_HEADER)
    runtime = tmp_path / "runtime.json"
    _write_runtime(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    monkeypatch.setenv(
        "LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", "http://127.0.0.1"
    )
    with OpenAICompatibleServer(
        token="gw-body",
        model_ids=["gw-model"],
        required_token=CUSTOM_SECRET,
        required_header_name=CUSTOM_HEADER,
    ) as server:
        monkeypatch.setenv(provider.base_url_variable, server.base_url)
        monkeypatch.setenv(provider.api_key_variable, CUSTOM_SECRET)
        models = fetch_live_models(provider.id, None)
        assert [item["name"] for item in models] == ["gw-model"]
        req = server.requests[0]
        assert req.extra_headers.get(CUSTOM_HEADER) == CUSTOM_SECRET
        assert req.authorization is None
        complete_chat(
            server.base_url,
            "gw-model",
            [{"role": "user", "content": "hi"}],
            api_key=CUSTOM_SECRET,
            auth_header_name=CUSTOM_HEADER,
        )
        assert server.requests[-1].extra_headers.get(CUSTOM_HEADER) == CUSTOM_SECRET


def test_cli_add_auth_header(tmp_path: Path) -> None:
    config = tmp_path / "registry.json"
    assert (
        cli_main(
            [
                "--config",
                str(config),
                "add",
                "--name",
                "CLI Vendor",
                "--auth-header",
                CUSTOM_HEADER,
            ]
        )
        == 0
    )
    provider = Registry.load(config).providers[0]
    assert provider.auth_header_name == CUSTOM_HEADER


def test_manifest_sets_header_metadata(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    registry.add("One", auth_header_name=CUSTOM_HEADER)
    package_dir = tmp_path / "pkg"
    write_generated(package_dir, registry.providers, version="0.1.0")
    document = json.loads((package_dir / "extension.json").read_text(encoding="utf-8"))
    variables = document["providers"][0]["metadata"]["variables"]
    key_var = variables[1]
    assert key_var["header_name"] == CUSTOM_HEADER
    assert key_var["is_header"] is True
    assert provider_env_key_documented(key_var["variable_key"], key_var["description"])


def provider_env_key_documented(variable_key: str, description: str) -> bool:
    return variable_key in description and "environment variable" in description