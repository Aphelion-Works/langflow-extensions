"""Apply fixed ``metadata.base_url`` for bundle-registered model providers.

Stock Langflow applies ``metadata.base_url`` only on the OpenRouter branch of
``get_llm``. Custom providers registered from this extension use the same
pattern: the URL is configured on the Custom model providers screen and must not
appear in Settings → Model providers.
"""

from __future__ import annotations


def install_metadata_base_url_hook() -> None:
    """Patch registered-provider connection wiring once per process."""
    from lfx.base.models.model_metadata import MODEL_PROVIDER_METADATA
    from lfx.base.models.unified_models import instantiation as instantiation_module
    from lfx.utils.util import transform_localhost_url

    if getattr(instantiation_module, "_lfx_custom_providers_base_url_hook", False):
        return

    original = instantiation_module._apply_registered_provider_connection

    def _apply_registered_provider_connection(
        provider: str, user_id, kwargs: dict
    ) -> None:
        original(provider, user_id, kwargs)
        if kwargs.get("base_url"):
            return
        from lfx.base.models.unified_models.provider_queries import (
            _canonical_provider_name,
        )

        provider_meta = MODEL_PROVIDER_METADATA.get(
            _canonical_provider_name(provider), {}
        )
        fixed = provider_meta.get("base_url")
        if isinstance(fixed, str) and fixed.strip():
            kwargs["base_url"] = transform_localhost_url(fixed.strip())

    instantiation_module._apply_registered_provider_connection = (
        _apply_registered_provider_connection
    )
    instantiation_module._lfx_custom_providers_base_url_hook = True