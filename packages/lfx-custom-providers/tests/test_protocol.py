"""Protocol-specific URLs, headers, and chat wiring."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from claude_server import ClaudeCompatibleServer
from lfx_custom_providers.cli import main as cli_main
from lfx_custom_providers.manifest import write_generated
from lfx_custom_providers.protocol import (
    ANTHROPIC_VERSION,
    PROTOCOL_CLAUDE,
    PROTOCOL_OPENAI,
    normalize_protocol,
)
from lfx_custom_providers.registry import Registry, RegistryError
from lfx_custom_providers.runtime import (
    auth_headers,
    complete_chat,
    fetch_live_models,
    iter_claude_sse_content,
    stream_chat,
)
from lfx_custom_providers.urls import chat_url, messages_url

CLAUDE_SECRET = "claude-secret-placeholder"


def _write_runtime(path: Path, registry: Registry) -> None:
    rows = []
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
        if item.protocol != PROTOCOL_OPENAI:
            row["protocol"] = item.protocol
        rows.append(row)
    path.write_text(
        json.dumps({"schema_version": 1, "providers": rows}),
        encoding="utf-8",
    )


def test_protocol_normalization_and_urls() -> None:
    assert normalize_protocol(None) == PROTOCOL_OPENAI
    assert normalize_protocol("claude_compatible") == PROTOCOL_CLAUDE
    with pytest.raises(Exception, match="protocol must"):
        normalize_protocol("grpc")
    root = "http://127.0.0.1:8000"
    assert chat_url(root, PROTOCOL_OPENAI).endswith("/v1/chat/completions")
    assert messages_url(root).endswith("/v1/messages")
    assert chat_url(root, PROTOCOL_CLAUDE).endswith("/v1/messages")


def test_registry_protocol_round_trip(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("Claude Gateway", protocol=PROTOCOL_CLAUDE)
    assert provider.protocol == PROTOCOL_CLAUDE
    legacy = Registry(tmp_path / "legacy.json")
    legacy.add("Legacy")
    assert legacy.providers[0].protocol == PROTOCOL_OPENAI
    exported = legacy.export_document(include_endpoints=False)
    assert "protocol" not in exported["providers"][0]
    registry.save()
    assert Registry.load(registry.path).providers[0].protocol == PROTOCOL_CLAUDE
    with pytest.raises(RegistryError, match="protocol must"):
        registry.add("Bad", protocol="unknown")


def test_claude_headers_without_stored_secret() -> None:
    headers = auth_headers(
        CLAUDE_SECRET,
        protocol=PROTOCOL_CLAUDE,
    )
    assert headers["x-api-key"] == CLAUDE_SECRET
    assert headers["anthropic-version"] == ANTHROPIC_VERSION
    assert "Authorization" not in headers


def test_claude_chat_uses_messages_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("Claude", protocol=PROTOCOL_CLAUDE)
    runtime = tmp_path / "runtime.json"
    _write_runtime(runtime, registry)
    monkeypatch.setenv("LFX_CUSTOM_PROVIDERS_REGISTRY", str(runtime))
    monkeypatch.setenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", "http://127.0.0.1")
    with ClaudeCompatibleServer(
        reply_text="claude-body",
        required_token=CLAUDE_SECRET,
    ) as server:
        monkeypatch.setenv(provider.base_url_variable, server.base_url)
        monkeypatch.setenv(provider.api_key_variable, CLAUDE_SECRET)
        models = fetch_live_models(provider.id, None)
        assert [item["name"] for item in models] == ["claude-test"]
        message = complete_chat(
            server.base_url,
            "claude-test",
            [{"role": "user", "content": "hi"}],
            api_key=CLAUDE_SECRET,
            protocol=PROTOCOL_CLAUDE,
        )
        assert message["content"] == "claude-body"
        assert server.requests[-1].path == "/v1/messages"
        assert (
            server.requests[-1].extra_headers.get("anthropic-version")
            == ANTHROPIC_VERSION
        )
        chunks = list(
            stream_chat(
                server.base_url,
                "claude-test",
                [{"role": "user", "content": "hi"}],
                api_key=CLAUDE_SECRET,
                protocol=PROTOCOL_CLAUDE,
            )
        )
        assert "".join(chunks) == "claude-body"


def test_iter_claude_sse_parses_deltas() -> None:
    lines = iter(
        [
            'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hi"}}',
            "data: [DONE]",
        ]
    )
    assert list(iter_claude_sse_content(lines)) == ["Hi"]


def test_manifest_records_protocol(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    registry.add("Claude", protocol=PROTOCOL_CLAUDE)
    package_dir = tmp_path / "pkg"
    write_generated(package_dir, registry.providers, version="0.1.0")
    extension = json.loads((package_dir / "extension.json").read_text(encoding="utf-8"))
    assert extension["providers"][0]["metadata"]["protocol"] == PROTOCOL_CLAUDE
    runtime = json.loads(
        (package_dir / "generated" / "registry.json").read_text(encoding="utf-8")
    )
    assert runtime["providers"][0]["protocol"] == PROTOCOL_CLAUDE


def test_cli_add_protocol(tmp_path: Path) -> None:
    config = tmp_path / "registry.json"
    assert (
        cli_main(
            [
                "--config",
                str(config),
                "add",
                "--name",
                "Claude CLI",
                "--protocol",
                "claude_compatible",
            ]
        )
        == 0
    )
    assert Registry.load(config).providers[0].protocol == PROTOCOL_CLAUDE
