"""Langflow integration hooks for custom model providers.

- Apply ``metadata.base_url`` at ChatOpenAI instantiation (OpenRouter pattern).
- Surface live-discovery failures on provider catalog rows as ``discovery_error``.
"""

from __future__ import annotations

from lfx_custom_providers.discovery_status import discovery_error_for


def install_custom_provider_hooks() -> None:
    """Install all Langflow patches used by generated provider hooks."""
    install_metadata_base_url_hook()
    install_discovery_error_hook()
    install_fixed_url_configured_hook()


def _fixed_url_provider_without_saved_key(provider: str) -> bool:
    """True when the URL is on Custom model providers and the API key is optional."""
    from lfx.base.models.model_metadata import MODEL_PROVIDER_METADATA
    from lfx.base.models.provider_registry import is_api_key_optional, is_registered

    if not is_registered(provider) or not is_api_key_optional(provider):
        return False
    meta = MODEL_PROVIDER_METADATA.get(provider, {})
    return bool(isinstance(meta.get("base_url"), str) and meta["base_url"].strip())


def install_fixed_url_configured_hook() -> None:
    """Treat fixed-endpoint custom providers as configured without a stored API key."""
    try:
        from langflow.api.v1 import models as models_module
    except ImportError:
        return
    if getattr(models_module, "_lfx_custom_providers_configured_hook", False):
        return

    original = models_module._get_enabled_providers_result

    async def _get_enabled_providers_result(*args, **kwargs):
        result = await original(*args, **kwargs)
        status = dict(result.get("provider_status") or {})
        enabled = set(result.get("enabled_providers") or [])
        changed = False
        for provider in list(status):
            if status.get(provider):
                continue
            if _fixed_url_provider_without_saved_key(provider):
                status[provider] = True
                enabled.add(provider)
                changed = True
        if not changed:
            return result
        updated = dict(result)
        updated["provider_status"] = status
        updated["enabled_providers"] = sorted(enabled)
        return updated

    models_module._get_enabled_providers_result = _get_enabled_providers_result
    models_module._lfx_custom_providers_configured_hook = True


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


def install_discovery_error_hook() -> None:
    """Attach ``discovery_error`` when custom provider live discovery fails."""
    import lfx.base.models.model_utils as model_utils_module
    from lfx.base.models.provider_registry import is_registered

    if getattr(model_utils_module, "_lfx_custom_providers_discovery_hook", False):
        return

    original_replace = model_utils_module.replace_with_live_models

    def replace_with_live_models(
        provider_models, user_id, enabled_providers, *args, **kwargs
    ):
        result = original_replace(
            provider_models, user_id, enabled_providers, *args, **kwargs
        )
        if not user_id:
            return result
        enabled = set(enabled_providers or [])
        for provider_dict in result:
            provider = provider_dict.get("provider")
            if not isinstance(provider, str) or provider not in enabled:
                continue
            if not is_registered(provider):
                continue
            if provider_dict.get("models"):
                provider_dict.pop("discovery_error", None)
                continue
            message = discovery_error_for(provider)
            if message:
                provider_dict["discovery_error"] = message
        return result

    model_utils_module.replace_with_live_models = replace_with_live_models
    model_utils_module._lfx_custom_providers_discovery_hook = True
