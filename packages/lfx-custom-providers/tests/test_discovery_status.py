"""Discovery errors and Activate placeholder handling."""

from __future__ import annotations

from pathlib import Path

import pytest
from lfx.base.models import model_utils
from lfx.base.models.provider_registry import clear, provider_id_for
from lfx.extension.loader import load_extension
from lfx_custom_providers.discovery_status import (
    discovery_error_for,
    is_activate_api_key_placeholder,
    record_discovery_error,
)
from lfx_custom_providers.langflow_connection import install_custom_provider_hooks
from lfx_custom_providers.manifest import write_generated
from lfx_custom_providers.registry import Registry
from lfx_custom_providers.runtime import fetch_live_models


@pytest.fixture(autouse=True)
def _registry() -> None:
    clear()
    yield
    clear()


def test_activate_placeholder_ignored_for_api_keys() -> None:
    key = "LF_CUSTOM_AABBCCDD_API_KEY"
    assert is_activate_api_key_placeholder(key, "http://localhost:11434")
    assert not is_activate_api_key_placeholder(key, "real-secret")
    assert not is_activate_api_key_placeholder(
        "LF_CUSTOM_AABBCCDD_BASE_URL", "http://localhost:11434"
    )


def test_fetch_records_discovery_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("Alpha", base_url="http://127.0.0.1:8000/v1")
    package_dir = tmp_path / "pkg"
    write_generated(package_dir, registry.providers, version="0.1.0")
    load_extension(package_dir)
    monkeypatch.setenv(
        "LFX_CUSTOM_PROVIDERS_REGISTRY",
        str(package_dir / "generated" / "registry.json"),
    )

    from lfx_custom_providers.runtime import ProviderEndpointError

    def raise_connect(*_a: object, **_k: object) -> list[str]:
        raise ProviderEndpointError("Could not connect to the provider.")

    monkeypatch.setattr("lfx_custom_providers.runtime.list_model_ids", raise_connect)
    assert fetch_live_models(provider.id, None) == []
    assert discovery_error_for(provider.canonical_name) == (
        "Could not connect to the provider."
    )


def test_replace_with_live_models_attaches_discovery_error(tmp_path: Path) -> None:
    registry = Registry(tmp_path / "registry.json")
    provider = registry.add("Alpha", base_url="http://127.0.0.1:8000/v1")
    package_dir = tmp_path / "pkg"
    write_generated(package_dir, registry.providers, version="0.1.0")
    load_extension(package_dir)
    install_custom_provider_hooks()
    record_discovery_error(provider.canonical_name, "Endpoint is down")
    rows = [{"provider": provider.canonical_name, "models": [], "num_models": 0}]
    model_utils.replace_with_live_models(
        rows,
        user_id="user",
        enabled_providers={provider.canonical_name},
    )
    assert rows[0]["discovery_error"] == "Endpoint is down"
    assert provider_id_for(provider.canonical_name) == provider.id
