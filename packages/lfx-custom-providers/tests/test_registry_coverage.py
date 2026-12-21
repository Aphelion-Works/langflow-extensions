"""Additional registry validation and IO error coverage."""

from __future__ import annotations

from pathlib import Path

import pytest
from lfx_custom_providers.registry import Registry, RegistryError


def test_registry_load_and_import_validation(tmp_path: Path) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(RegistryError, match="Could not read"):
        Registry.load(broken)

    registry = Registry(tmp_path / "registry.json")
    with pytest.raises(RegistryError, match="not contain any providers"):
        registry.import_document({"schema_version": 1, "providers": []})

    first = registry.add("One")
    second = registry.add("Two")
    with pytest.raises(RegistryError, match="already used"):
        registry.rename(second.id, first.display_name)


def test_registry_document_shape_errors(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    with pytest.raises(RegistryError, match="JSON object"):
        registry.import_document([])
    with pytest.raises(RegistryError, match="schema_version"):
        registry.import_document({"schema_version": 9, "providers": []})
    with pytest.raises(RegistryError, match="providers list"):
        registry.import_document({"schema_version": 1, "providers": "nope"})
