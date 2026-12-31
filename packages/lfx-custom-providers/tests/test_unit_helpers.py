"""Unit tests for small modules: parsing, urls, identity, redaction, packaging."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from lfx_custom_providers.identity import (
    IdentityError,
    canonical_name_for,
    new_suffix,
    provider_id_for,
    suffix_from_provider_id,
    validate_display_name,
    variable_keys_for,
)
from lfx_custom_providers.packaging import (
    _preserve_previous_wheel,
    content_hash,
    desktop_python,
    install_command,
    package_root,
    version_for,
)
from lfx_custom_providers.parsing import MAX_MODELS, parse_model_ids
from lfx_custom_providers.protocol import PROTOCOL_CLAUDE, PROTOCOL_OPENAI
from lfx_custom_providers.redaction import redact_text
from lfx_custom_providers.registry import Registry
from lfx_custom_providers.urls import (
    ApiRootError,
    chat_completions_url,
    chat_url,
    ensure_v1_root,
    messages_url,
    models_url,
    normalize_api_root,
)


def test_parse_model_ids_shapes_and_limits() -> None:
    assert parse_model_ids({"data": [{"id": "a"}, {"id": "b"}, {"id": "a"}]}) == [
        "a",
        "b",
    ]
    assert parse_model_ids([{"id": "x"}, "y", {"id": ""}, {}]) == ["x", "y"]
    assert parse_model_ids({"data": "nope"}) == []
    assert parse_model_ids("not-a-list") == []
    many = {"data": [{"id": f"m{i}"} for i in range(MAX_MODELS + 5)]}
    assert len(parse_model_ids(many)) == MAX_MODELS


def test_normalize_api_root_and_urls() -> None:
    with pytest.raises(ApiRootError, match="query string"):
        normalize_api_root("http://127.0.0.1?other=1")
    assert normalize_api_root("127.0.0.1:8000") == "http://127.0.0.1:8000"
    assert ensure_v1_root("http://127.0.0.1:8000") == "http://127.0.0.1:8000/v1"
    assert ensure_v1_root("http://127.0.0.1:8000/v1") == "http://127.0.0.1:8000/v1"
    assert models_url("127.0.0.1:8000").endswith("/v1/models")
    assert chat_completions_url("127.0.0.1:8000").endswith("/v1/chat/completions")
    assert messages_url("127.0.0.1:8000").endswith("/v1/messages")
    assert chat_url("127.0.0.1:8000", PROTOCOL_CLAUDE).endswith("/v1/messages")
    assert chat_url("127.0.0.1:8000", PROTOCOL_OPENAI).endswith("/v1/chat/completions")


@pytest.mark.parametrize(
    "value,match",
    [
        (123, "string"),
        ("", "empty"),
        ("has space", "whitespace"),
        (r"http://127.0.0.1\evil", "backslash"),
        ("ftp://x", "http or https"),
        ("http://user:pass@127.0.0.1", "credentials"),
        ("http://127.0.0.1#frag", "fragment"),
        ("http://127.0.0.1?api_key=1", "query"),
        ("http://127.0.0.1?=", "query"),
        ("http:///onlypath", "host"),
        ("http://127.0.0.1/a/../b", "traversal"),
    ],
)
def test_normalize_api_root_rejects_bad_values(value: object, match: str) -> None:
    with pytest.raises(ApiRootError, match=match):
        normalize_api_root(value)  # type: ignore[arg-type]


def test_identity_helpers_and_display_name_rules() -> None:
    suffix = new_suffix()
    provider_id = provider_id_for(suffix)
    assert suffix_from_provider_id(provider_id) == suffix
    assert canonical_name_for(suffix).startswith("Custom OpenAI ")
    assert variable_keys_for(suffix)[0].startswith("LF_CUSTOM_")
    with pytest.raises(IdentityError):
        provider_id_for("short")
    with pytest.raises(IdentityError):
        suffix_from_provider_id("not-local")
    with pytest.raises(IdentityError, match="built-in"):
        validate_display_name("OpenAI", taken=set())
    with pytest.raises(IdentityError, match="already used"):
        validate_display_name("Taken", taken={"taken"})
    with pytest.raises(IdentityError, match="control"):
        validate_display_name("bad\ttab", taken=set())


def test_redact_text_masks_secrets() -> None:
    sample = "Bearer sk-secret api_key=abc Authorization=zzz token: leaked"
    redacted = redact_text(sample)
    assert "sk-secret" not in redacted
    assert "[redacted]" in redacted


def test_packaging_metadata_and_wheel_rollback(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    registry.add("One")
    digest = content_hash(registry)
    assert len(digest) == 12
    assert version_for(registry).startswith(f"0.1.0+r.{digest}")
    wheel = tmp_path / "lfx_custom_providers-0.1.0-py3-none-any.whl"
    wheel.write_bytes(b"wheel")
    outdir = tmp_path / "dist"
    outdir.mkdir()
    shutil.copy(wheel, outdir / wheel.name)
    _preserve_previous_wheel(outdir)
    assert not list(outdir.glob("*.whl"))
    assert (outdir / "rollback" / wheel.name).is_file()
    command = install_command(Path("/tmp/python"), wheel)
    assert command[-1] == str(wheel)
    root = package_root()
    assert root.name == "lfx-custom-providers"
    assert (root / "pyproject.toml").is_file()
    assert (root / "src" / "lfx_custom_providers").is_dir()
    assert desktop_python().name == "python"


def test_assemble_wheel_from_stage_without_build_frontend(tmp_path: Path) -> None:
    from lfx_custom_providers.packaging import assemble_wheel_from_stage

    stage = tmp_path / "stage"
    package_src = stage / "src" / "lfx_custom_providers"
    package_src.mkdir(parents=True)
    (package_src / "__init__.py").write_text('"""pkg"""\n', encoding="utf-8")
    (package_src / "extension.json").write_text("{}\n", encoding="utf-8")
    outdir = tmp_path / "dist"
    outdir.mkdir()
    wheel = assemble_wheel_from_stage(stage, outdir, "0.1.0+r.testhash")
    assert wheel.is_file()
    assert wheel.name == "lfx_custom_providers-0.1.0+r.testhash-py3-none-any.whl"


def test_manifest_document_rejects_empty(tmp_path: Path) -> None:
    from lfx_custom_providers.manifest import hooks_source, manifest_document

    with pytest.raises(Exception, match="No providers"):
        manifest_document([], version="0.1.0")
    with pytest.raises(Exception, match="No providers"):
        hooks_source([])
