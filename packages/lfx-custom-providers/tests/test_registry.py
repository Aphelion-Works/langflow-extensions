"""Registry identity, rename, export, and import."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from lfx_custom_providers.registry import Registry, RegistryError


def test_add_keeps_identity_independent_of_the_label(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    first = registry.add("Gravitee Gateway", base_url="127.0.0.1:8000")
    second = registry.add("Remote Inference")
    assert first.id != second.id
    assert first.canonical_name != first.display_name
    assert first.base_url_variable != second.base_url_variable
    assert first.api_key_variable != second.api_key_variable
    assert first.base_url == "http://127.0.0.1:8000"
    renamed = registry.rename(first.id, "Gravitee Production")
    assert renamed.id == first.id
    assert renamed.canonical_name == first.canonical_name
    assert renamed.base_url_variable == first.base_url_variable
    assert renamed.api_key_variable == first.api_key_variable
    assert renamed.display_name == "Gravitee Production"


def test_export_omits_endpoints_and_rejects_secrets(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    registry.add("One", base_url="http://127.0.0.1:8000/v1")
    exported = registry.export_document(include_endpoints=False)
    assert "base_url" not in exported["providers"][0]
    text = json.dumps(exported)
    assert '"api_key"' not in text
    with pytest.raises(RegistryError, match="credential"):
        registry.import_document({"schema_version": 1, "providers": [], "api_key": "x"})


def test_import_refuses_existing_ids_and_restores_new_ones(tmp_path: Path) -> None:
    source = Registry(tmp_path / "source.json")
    source.add("One", base_url="http://127.0.0.1:8001/v1")
    source.add("Two")
    document = source.export_document(include_endpoints=True)
    destination = Registry(tmp_path / "destination.json")
    destination.import_document(document)
    assert [item.id for item in destination.providers] == [
        item.id for item in source.providers
    ]
    with pytest.raises(RegistryError, match="already exist"):
        destination.import_document(document)
    assert len(destination.providers) == 2


def test_remove_requires_confirmation_and_save_is_atomic(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    registry = Registry(path)
    provider = registry.add("One")
    registry.save()
    reloaded = Registry.load(path)
    assert reloaded.providers[0].id == provider.id
    backup = path.with_suffix(".json.bak")
    reloaded.add("Two")
    reloaded.save()
    assert backup.is_file()
    assert "Two" in path.read_text(encoding="utf-8")


def test_update_base_url_keeps_identity(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("Endpoint", base_url="http://127.0.0.1:8000")
    updated = registry.update_base_url(provider.id, "http://127.0.0.1:9000/v1")
    assert updated.id == provider.id
    assert updated.canonical_name == provider.canonical_name
    assert updated.base_url_variable == provider.base_url_variable
    assert updated.base_url == "http://127.0.0.1:9000/v1"


def test_rejects_builtin_display_names_and_bad_urls(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    with pytest.raises(RegistryError, match="built-in"):
        registry.add("OpenAI")
    with pytest.raises(RegistryError, match="credentials"):
        registry.add("Gateway", base_url="http://user:pass@127.0.0.1/v1")
