"""Live model discovery and credential checks for the llama.cpp provider.

Both callables are referenced from ``extension.json`` and imported by lfx only
when the provider is used. Discovery failures return an empty model list.
Validation failures raise ``ValueError`` with a redacted message.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import httpx
from lfx.base.models.model_metadata import create_model_metadata
from lfx.base.models.model_utils import MIN_DEFAULT_MODELS, get_provider_variable_value
from lfx.base.models.provider_ssrf import ensure_credential_endpoint_allowed
from lfx.base.models.unified_models.credentials import provider_variable_from_env
from lfx.services.variable.request_scope import is_env_fallback_disabled
from lfx.utils.ssrf_httpx import ssrf_safe_httpx_get
from lfx.utils.ssrf_protection import SSRFProtectionError

from lfx_llamacpp.branding import LLAMACPP_BRAND_ICON
from lfx_llamacpp.parsing import parse_model_ids
from lfx_llamacpp.redaction import redact_text
from lfx_llamacpp.urls import ApiRootError, models_url

if TYPE_CHECKING:
    from uuid import UUID

logger = logging.getLogger(__name__)

PROVIDER_NAME = "llama.cpp"
BASE_URL_VARIABLE = "LLAMACPP_BASE_URL"
API_KEY_VARIABLE = "LLAMACPP_API_KEY"
ICON = LLAMACPP_BRAND_ICON
DISCOVERY_TIMEOUT_SECONDS = 5.0
VALIDATION_TIMEOUT_SECONDS = 10.0


class LlamaCppEndpointError(Exception):
    """A llama.cpp discovery or validation request failed."""


def fetch_live_llamacpp_models(
    user_id: UUID | str | None, model_type: str = "llm"
) -> list[dict[str, Any]]:
    """Return chat models from the configured llama.cpp server.

    Embedding discovery is intentionally empty. This provider does not advertise
    embeddings. Transport and parse failures return an empty list so one
    unreachable server does not break the model catalog.
    """
    if model_type != "llm":
        return []
    base_url = _configured_base_url(user_id)
    if not base_url:
        return []
    try:
        model_ids = list_model_ids(
            base_url,
            _configured_api_key(user_id),
            timeout=DISCOVERY_TIMEOUT_SECONDS,
        )
    except LlamaCppEndpointError as exc:
        logger.debug("Could not fetch live llama.cpp models: %s", redact_text(str(exc)))
        return []
    return [
        create_model_metadata(
            provider=PROVIDER_NAME,
            name=model_id,
            icon=ICON,
            model_type="llm",
            tool_calling=True,
            default=index < MIN_DEFAULT_MODELS,
        )
        for index, model_id in enumerate(model_ids)
    ]


def validate_llamacpp_credentials(
    provider: str,  # noqa: ARG001 - registry validator contract
    variables: dict[str, str],
    model_name: str | None = None,
) -> None:
    """Probe ``/v1/models`` with this provider's own URL and key.

    ``provider`` is part of the lfx validator contract and is unused. When
    ``model_name`` is set and the server returned a non-empty list that does
    not contain it, validation fails. An empty list is still a successful
    connection: the server may still be loading a model.
    """
    base_url = variables.get(BASE_URL_VARIABLE, "")
    if not isinstance(base_url, str) or not base_url.strip():
        message = "llama.cpp base URL is required. Set LLAMACPP_BASE_URL to the server API root."
        raise ValueError(message)
    api_key = variables.get(API_KEY_VARIABLE)
    if not isinstance(api_key, str) or not api_key.strip():
        api_key = None
    try:
        model_ids = list_model_ids(
            base_url, api_key, timeout=VALIDATION_TIMEOUT_SECONDS
        )
    except LlamaCppEndpointError as exc:
        raise ValueError(redact_text(str(exc))) from exc
    if model_name and model_ids and model_name not in model_ids:
        message = f"Model {model_name!r} is not in the llama.cpp server model list."
        raise ValueError(message)


def list_model_ids(base_url: str, api_key: str | None, *, timeout: float) -> list[str]:
    """GET the models endpoint and return exact ids.

    Raises:
        LlamaCppEndpointError: The URL is invalid or the request failed. The
            message is safe to show; it does not include the API key.
    """
    try:
        url = models_url(base_url)
    except ApiRootError as exc:
        raise LlamaCppEndpointError(str(exc)) from exc

    _refuse_env_credential(api_key, url)
    headers = _authorization_header(api_key)
    try:
        response = ssrf_safe_httpx_get(
            url, headers=headers, timeout=timeout, follow_redirects=False
        )
    except SSRFProtectionError as exc:
        raise LlamaCppEndpointError(_ssrf_message(exc)) from exc
    except httpx.TimeoutException as exc:
        raise LlamaCppEndpointError(
            "Connection to the llama.cpp server timed out while listing models. "
            "The server may still be loading a model."
        ) from exc
    except httpx.ConnectError as exc:
        raise LlamaCppEndpointError(
            "Could not connect to the llama.cpp server. Check that it is running and the base URL is correct."
        ) from exc
    except httpx.RequestError as exc:
        raise LlamaCppEndpointError(
            "Could not reach the llama.cpp server while listing models."
        ) from exc

    if response.status_code in {301, 302, 303, 307, 308}:
        raise LlamaCppEndpointError(
            "The llama.cpp server returned a redirect. Redirects are not followed."
        )
    if response.status_code in {401, 403}:
        raise LlamaCppEndpointError(
            "Authentication failed for the llama.cpp server. Check LLAMACPP_API_KEY, "
            "or leave it empty when the server has authentication disabled."
        )
    if response.status_code >= 400:
        raise LlamaCppEndpointError(
            f"The llama.cpp server returned HTTP {response.status_code} for the models list. "
            "Check that the base URL is the OpenAI-compatible API root."
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise LlamaCppEndpointError(
            "The llama.cpp server returned a models list that is not valid JSON."
        ) from exc
    return parse_model_ids(payload)


def _configured_base_url(user_id: UUID | str | None) -> str | None:
    try:
        value = get_provider_variable_value(user_id, BASE_URL_VARIABLE)
    except Exception:
        logger.debug("Could not read %s", BASE_URL_VARIABLE, exc_info=True)
        value = None
    if isinstance(value, str) and value.strip():
        return value.strip()
    if is_env_fallback_disabled():
        return None
    return provider_variable_from_env(BASE_URL_VARIABLE)


def _configured_api_key(user_id: UUID | str | None) -> str | None:
    """Return this provider's key only.

    ``OPENAI_API_KEY`` is never consulted. The key is optional, so the generic
    required-variable environment fallback would skip it; read this variable's
    own environment value when the stored value is absent.
    """
    try:
        value = get_provider_variable_value(user_id, API_KEY_VARIABLE)
    except Exception:
        logger.debug("Could not read %s", API_KEY_VARIABLE, exc_info=True)
        value = None
    if isinstance(value, str) and value.strip():
        return value.strip()
    if is_env_fallback_disabled():
        return None
    return provider_variable_from_env(API_KEY_VARIABLE)


def _refuse_env_credential(api_key: str | None, url: str) -> None:
    """Block an operator environment credential from leaving to a custom host.

    A key saved in Langflow settings is not an environment value, so it can be
    sent to the configured llama.cpp server. A key copied from the process
    environment can be sent only when the host is in
    ``LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS``.
    """
    if not api_key:
        return
    try:
        ensure_credential_endpoint_allowed(api_key, url, sdk_env_fallback=None)
    except ValueError as exc:
        raise LlamaCppEndpointError(redact_text(str(exc))) from exc


def _authorization_header(api_key: str | None) -> dict[str, str]:
    if not api_key:
        return {}
    return {"Authorization": f"Bearer {api_key}"}


def _ssrf_message(exc: SSRFProtectionError) -> str:
    text = redact_text(str(exc))
    return (
        "Langflow SSRF protection blocked the llama.cpp base URL. "
        "Literal loopback addresses such as 127.0.0.1 and localhost are allowed by default. "
        "A LAN or other private host must be added to LANGFLOW_SSRF_ALLOWED_HOSTS. "
        "Do not disable SSRF protection. "
        f"Details: {text}"
    )
