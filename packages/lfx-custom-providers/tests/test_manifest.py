"""Generated manifests load on lfx 1.13.5 without touching stock providers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from lfx.base.models.model_metadata import MODEL_PROVIDER_METADATA
from lfx.base.models.provider_registry import clear, provider_id_for
from lfx.extension.loader import load_extension
from lfx.extension.validate import validate_extension
from lfx_custom_providers.identity import enabled_variable_key_for
from lfx_custom_providers.manifest import write_generated
from lfx_custom_providers.packaging import build_wheel, version_for
from lfx_custom_providers.registry import Registry

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _registry():
    clear()
    yield
    clear()


def _registry_of(count: int, directory: Path) -> Registry:
    registry = Registry(directory / "registry.json")
    for index in range(count):
        registry.add(f"Endpoint {index}")
    return registry


def test_manifest_hides_base_url_when_configured(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add(
        "Fictional Endpoint Alpha", base_url="http://127.0.0.1:8000/v1"
    )
    package_dir = tmp_path / "pkg"
    write_generated(package_dir, registry.providers, version="0.1.0")
    document = json.loads((package_dir / "extension.json").read_text(encoding="utf-8"))
    metadata = document["providers"][0]["metadata"]
    assert metadata["base_url"] == "http://127.0.0.1:8000/v1"
    assert document["providers"][0]["display_name"] == provider.display_name
    suffix = provider.id.rsplit(".", maxsplit=1)[-1]
    keys = [item["variable_key"] for item in metadata["variables"]]
    assert keys == [
        enabled_variable_key_for(suffix),
        provider.api_key_variable,
    ]
    assert metadata["variables"][0]["required"] is True
    assert metadata["variables"][0]["options"] == ["enabled"]
    runtime = json.loads(
        (package_dir / "generated" / "registry.json").read_text(encoding="utf-8")
    )
    assert runtime["providers"][0]["base_url"] == "http://127.0.0.1:8000/v1"


def test_one_two_and_twenty_providers_validate(tmp_path: Path) -> None:
    for count in (1, 2, 20):
        registry = _registry_of(count, tmp_path / str(count))
        package_dir = tmp_path / str(count) / "pkg"
        write_generated(package_dir, registry.providers, version="0.1.0")
        report = validate_extension(package_dir)
        assert report.ok, [error.message for error in report.errors]
        document = json.loads(
            (package_dir / "extension.json").read_text(encoding="utf-8")
        )
        assert len(document["providers"]) == count
        ids = [item["provider_id"] for item in document["providers"]]
        assert len(set(ids)) == count


def test_empty_registry_is_not_built(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    with pytest.raises(Exception, match="empty"):
        build_wheel(registry, source_root=PACKAGE_ROOT, outdir=tmp_path / "dist")


def test_rename_keeps_saved_provider_identity(tmp_path: Path) -> None:
    registry = _registry_of(1, tmp_path)
    provider = registry.providers[0]
    package_dir = PACKAGE_ROOT / "src" / "lfx_custom_providers"
    generated = package_dir / "generated"
    extension = package_dir / "extension.json"
    try:
        write_generated(package_dir, registry.providers, version="0.1.0")
        _drop_generated_modules()
        load_extension(package_dir)
        assert provider_id_for(provider.canonical_name) == provider.id
        assert MODEL_PROVIDER_METADATA["OpenAI"]["provider_id"] != provider.id
        flow = {"provider": provider.canonical_name, "model": "org/model-name"}
        registry.rename(provider.id, "Renamed Label")
        exported = registry.export_document(include_endpoints=False)
        restored = Registry(tmp_path / "restored.json")
        restored.import_document(exported)
        assert restored.providers[0].id == provider.id
        assert restored.providers[0].canonical_name == provider.canonical_name
        write_generated(package_dir, registry.providers, version="0.1.0")
        clear()
        _drop_generated_modules()
        load_extension(package_dir)
        assert provider_id_for(flow["provider"]) == provider.id
        assert provider_id_for("Renamed Label") == provider.id
        metadata = MODEL_PROVIDER_METADATA[provider.canonical_name]
        assert metadata["provider_id"] == provider.id
        assert metadata["display_name"] == "Renamed Label"
        suffix = provider.id.rsplit(".", maxsplit=1)[-1]
        keys = [item["variable_key"] for item in metadata["variables"]]
        if provider.base_url:
            assert keys == [
                enabled_variable_key_for(suffix),
                provider.api_key_variable,
            ]
        else:
            assert keys == [provider.api_key_variable]
    finally:
        _drop_generated_modules()
        if generated.exists():
            for child in generated.iterdir():
                child.unlink()
            generated.rmdir()
        if extension.exists():
            extension.unlink()


def _drop_generated_modules() -> None:
    import sys

    for name in list(sys.modules):
        if name.startswith("lfx_custom_providers.generated"):
            del sys.modules[name]


def test_wheel_version_changes_when_the_registry_changes(tmp_path: Path) -> None:
    registry = _registry_of(1, tmp_path)
    first = version_for(registry)
    registry.rename(registry.providers[0].id, "After")
    second = version_for(registry)
    assert first != second
    assert first.startswith("0.1.0+r.")
