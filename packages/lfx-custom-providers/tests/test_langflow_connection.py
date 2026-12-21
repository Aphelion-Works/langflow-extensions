"""Metadata base_url hook for bundle-registered ChatOpenAI providers."""

from __future__ import annotations

from lfx.base.models.model_metadata import MODEL_PROVIDER_METADATA
from lfx.base.models.unified_models import instantiation as instantiation_module
from lfx_custom_providers.langflow_connection import install_metadata_base_url_hook


def test_hook_applies_metadata_base_url() -> None:
    name = "Custom OpenAI Hook Test"
    MODEL_PROVIDER_METADATA[name] = {
        "base_url": "http://127.0.0.1:8000/v1",
        "variables": [],
    }
    try:
        install_metadata_base_url_hook()
        kwargs: dict[str, object] = {}
        instantiation_module._apply_registered_provider_connection(name, None, kwargs)
        assert kwargs["base_url"] == "http://127.0.0.1:8000/v1"
    finally:
        MODEL_PROVIDER_METADATA.pop(name, None)