"""Discovery, validation, and chat for one registered provider at a time."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
from lfx.base.models.model_metadata import create_model_metadata
from lfx.base.models.model_utils import MIN_DEFAULT_MODELS, get_provider_variable_value
from lfx.base.models.provider_ssrf import ensure_credential_endpoint_allowed
from lfx.base.models.unified_models.credentials import provider_variable_from_env
from lfx.services.variable.request_scope import is_env_fallback_disabled
from lfx.utils.ssrf_httpx import (
    ssrf_protected_httpx_client_kwargs_for_url,
    ssrf_safe_httpx_get,
    ssrf_safe_httpx_post,
)
from lfx.utils.ssrf_protection import SSRFProtectionError

from lfx_custom_providers.parsing import parse_model_ids
from lfx_custom_providers.redaction import redact_text
from lfx_custom_providers.urls import ApiRootError, chat_completions_url, models_url

if TYPE_CHECKING:
    from uuid import UUID

logger = logging.getLogger(__name__)

ICON = "Bot"
DISCOVERY_TIMEOUT_SECONDS = 5.0
VALIDATION_TIMEOUT_SECONDS = 10.0
DEFAULT_CHAT_TIMEOUT_SECONDS = 60.0
UNAUTHENTICATED_PLACEHOLDER = "EMPTY"
DEFAULT_AUTH_HEADER_NAME = "Authorization"


class ProviderEndpointError(Exception):
    """A discovery or validation request failed for one provider."""


def fetch_live_models(
    provider_id: str, user_id: UUID | str | None, model_type: str = "llm"
) -> list[dict[str, Any]]:
    """Return chat models for one provider. Failures stay inside that provider."""
    if model_type != "llm":
        return []
    record = _runtime_record(provider_id)
    base_url = _read_variable(user_id, record["base_url_variable"])
    if not base_url:
        return []
    try:
        model_ids = list_model_ids(
            base_url,
            _read_variable(user_id, record["api_key_variable"]),
            timeout=DISCOVERY_TIMEOUT_SECONDS,
            auth_header_name=record.get("auth_header_name"),
        )
    except ProviderEndpointError as exc:
        logger.debug(
            "Could not fetch models for %s: %s",
            record["canonical_name"],
            redact_text(str(exc)),
        )
        return []
    return [
        create_model_metadata(
            provider=record["canonical_name"],
            name=model_id,
            icon=ICON,
            model_type="llm",
            tool_calling=bool(record["tool_calling"]),
            default=index < MIN_DEFAULT_MODELS,
        )
        for index, model_id in enumerate(model_ids)
    ]


def validate_credentials(
    provider_id: str,
    provider: str,
    variables: dict[str, str],
    model_name: str | None = None,
) -> None:
    """Probe ``/v1/models`` with this provider's own URL and key."""
    record = _runtime_record(provider_id)
    if provider != record["canonical_name"]:
        message = "Validator was called for a different provider."
        raise ValueError(message)
    base_url = variables.get(record["base_url_variable"], "")
    if not isinstance(base_url, str) or not base_url.strip():
        message = (
            f"{record['canonical_name']} base URL is required. "
            f"Set {record['base_url_variable']} to the server API root."
        )
        raise ValueError(message)
    api_key = variables.get(record["api_key_variable"])
    if not isinstance(api_key, str) or not api_key.strip():
        api_key = None
    try:
        model_ids = list_model_ids(
            base_url,
            api_key,
            timeout=VALIDATION_TIMEOUT_SECONDS,
            auth_header_name=record.get("auth_header_name"),
        )
    except ProviderEndpointError as exc:
        raise ValueError(redact_text(str(exc))) from exc
    if model_name and model_ids and model_name not in model_ids:
        message = (
            f"Model {model_name!r} is not in the {record['canonical_name']} model list."
        )
        raise ValueError(message)


def list_model_ids(
    base_url: str,
    api_key: str | None,
    *,
    timeout: float,
    auth_header_name: str | None = None,
) -> list[str]:
    """GET the models endpoint and return exact ids."""
    try:
        url = models_url(base_url)
    except ApiRootError as exc:
        raise ProviderEndpointError(str(exc)) from exc
    _refuse_env_credential(api_key, url)
    try:
        response = ssrf_safe_httpx_get(
            url,
            headers=auth_headers(
                api_key, auth_header_name=auth_header_name, unauthenticated=False
            ),
            timeout=timeout,
            follow_redirects=False,
        )
    except SSRFProtectionError as exc:
        raise ProviderEndpointError(_ssrf_message(exc)) from exc
    except httpx.TimeoutException as exc:
        raise ProviderEndpointError(
            "Connection timed out while listing models. "
            "The server may still be loading a model."
        ) from exc
    except httpx.ConnectError as exc:
        raise ProviderEndpointError(
            "Could not connect to the provider. Check that it is running and the base URL is correct."
        ) from exc
    except httpx.RequestError as exc:
        raise ProviderEndpointError(
            "Could not reach the provider while listing models."
        ) from exc
    return _model_ids_from_response(response)


def authorization_value(api_key: str | None, *, unauthenticated: bool) -> str | None:
    """Return the bearer value to send, or None when no header should be sent."""
    if api_key:
        return api_key
    if unauthenticated:
        return UNAUTHENTICATED_PLACEHOLDER
    return None


def complete_chat(
    api_root: str,
    model: str,
    messages: list[dict[str, Any]],
    *,
    api_key: str | None = None,
    unauthenticated: bool = False,
    auth_header_name: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    tools: list[dict[str, Any]] | None = None,
    timeout: float = DEFAULT_CHAT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """POST one non-streaming chat completion and return the assistant message."""
    url = _chat_url(api_root)
    _refuse_chat_credential(
        authorization_value(api_key, unauthenticated=unauthenticated), url
    )
    body = _request_body(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        tools=tools,
        stream=False,
    )
    try:
        response = ssrf_safe_httpx_post(
            url,
            headers=auth_headers(
                api_key,
                auth_header_name=auth_header_name,
                unauthenticated=unauthenticated,
            ),
            json=body,
            timeout=timeout,
        )
    except SSRFProtectionError as exc:
        raise ValueError(redact_text(str(exc))) from exc
    except httpx.TimeoutException as exc:
        raise ValueError("The provider chat request timed out.") from exc
    except httpx.ConnectError as exc:
        raise ValueError("Could not connect to the provider for chat.") from exc
    except httpx.RequestError as exc:
        raise ValueError(
            "The provider chat request failed before a response arrived."
        ) from exc
    _raise_for_status(response)
    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError(
            "The provider returned a chat response that is not valid JSON."
        ) from exc
    return _assistant_message(payload)


def stream_chat(
    api_root: str,
    model: str,
    messages: list[dict[str, Any]],
    *,
    api_key: str | None = None,
    unauthenticated: bool = False,
    auth_header_name: str | None = None,
    timeout: float = DEFAULT_CHAT_TIMEOUT_SECONDS,
) -> Iterator[str]:
    """Yield content deltas from a Server-Sent Events chat stream."""
    url = _chat_url(api_root)
    _refuse_chat_credential(
        authorization_value(api_key, unauthenticated=unauthenticated), url
    )
    body = _request_body(
        model=model,
        messages=messages,
        temperature=None,
        max_tokens=None,
        tools=None,
        stream=True,
    )
    sync_kwargs, _async_kwargs = ssrf_protected_httpx_client_kwargs_for_url(url)
    client_kwargs = dict(sync_kwargs)
    client_kwargs["timeout"] = timeout
    client_kwargs.setdefault("follow_redirects", False)
    headers = auth_headers(
        api_key,
        auth_header_name=auth_header_name,
        unauthenticated=unauthenticated,
    )
    try:
        with httpx.Client(**client_kwargs) as client:
            with client.stream("POST", url, headers=headers, json=body) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    raise ValueError(
                        "The provider returned a redirect. Redirects are not followed."
                    )
                if response.status_code >= 400:
                    response.read()
                    raise ValueError(
                        f"The provider returned HTTP {response.status_code} for chat."
                    )
                yield from iter_sse_content(response.iter_lines())
    except SSRFProtectionError as exc:
        raise ValueError(redact_text(str(exc))) from exc
    except httpx.TimeoutException as exc:
        raise ValueError("The provider chat stream timed out.") from exc
    except httpx.RequestError as exc:
        raise ValueError("The provider chat stream failed.") from exc


def iter_sse_content(lines: Iterator[str]) -> Iterator[str]:
    """Yield text deltas from OpenAI-style ``data:`` lines."""
    for line in lines:
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            if data == "[DONE]":
                return
            continue
        try:
            payload = json.loads(data)
        except ValueError:
            continue
        if not isinstance(payload, dict):
            continue
        for choice in payload.get("choices") or []:
            if not isinstance(choice, dict):
                continue
            delta = choice.get("delta") or {}
            if not isinstance(delta, dict):
                continue
            content = delta.get("content")
            if isinstance(content, str) and content:
                yield content


def _runtime_record(provider_id: str) -> dict[str, Any]:
    override = os.environ.get("LFX_CUSTOM_PROVIDERS_REGISTRY")
    path = (
        Path(override)
        if override
        else Path(__file__).resolve().parent / "generated" / "registry.json"
    )
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProviderEndpointError(
            "The generated provider registry is missing. Rebuild the package."
        ) from exc
    for row in document.get("providers") or []:
        if isinstance(row, dict) and row.get("id") == provider_id:
            return row
    raise ProviderEndpointError(f"Provider {provider_id} is not in the built package.")


def _read_variable(user_id: UUID | str | None, key: str) -> str | None:
    try:
        value = get_provider_variable_value(user_id, key)
    except Exception:
        logger.debug("Could not read %s", key, exc_info=True)
        value = None
    if isinstance(value, str) and value.strip():
        return value.strip()
    if is_env_fallback_disabled():
        return None
    return provider_variable_from_env(key)


def _model_ids_from_response(response: httpx.Response) -> list[str]:
    if response.status_code in {301, 302, 303, 307, 308}:
        raise ProviderEndpointError(
            "The provider returned a redirect. Redirects are not followed."
        )
    if response.status_code in {401, 403}:
        raise ProviderEndpointError(
            "Authentication failed. Check this provider's API key, "
            "or leave it empty when the server has authentication disabled."
        )
    if response.status_code >= 400:
        raise ProviderEndpointError(
            f"The provider returned HTTP {response.status_code} for the models list."
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise ProviderEndpointError(
            "The provider returned a models list that is not valid JSON."
        ) from exc
    return parse_model_ids(payload)


def _refuse_env_credential(api_key: str | None, url: str) -> None:
    if not api_key:
        return
    try:
        ensure_credential_endpoint_allowed(api_key, url, sdk_env_fallback=None)
    except ValueError as exc:
        raise ProviderEndpointError(redact_text(str(exc))) from exc


def _refuse_chat_credential(api_key: str | None, url: str) -> None:
    if not api_key:
        return
    try:
        ensure_credential_endpoint_allowed(api_key, url, sdk_env_fallback=None)
    except ValueError as exc:
        raise ValueError(redact_text(str(exc))) from exc


def auth_header_value(credential: str, auth_header_name: str | None) -> str:
    """Format the credential for the configured header."""
    header = auth_header_name or DEFAULT_AUTH_HEADER_NAME
    if header.lower() == DEFAULT_AUTH_HEADER_NAME.lower():
        return f"Bearer {credential}"
    return credential


def auth_headers(
    api_key: str | None,
    *,
    auth_header_name: str | None = None,
    unauthenticated: bool = False,
) -> dict[str, str]:
    """Build request headers for a provider credential."""
    token = authorization_value(api_key, unauthenticated=unauthenticated)
    if token is None:
        return {}
    header = auth_header_name or DEFAULT_AUTH_HEADER_NAME
    return {header: auth_header_value(token, auth_header_name)}


def _chat_url(api_root: str) -> str:
    try:
        return chat_completions_url(api_root)
    except ApiRootError as exc:
        raise ValueError(str(exc)) from exc


def _request_body(
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None,
    max_tokens: int | None,
    tools: list[dict[str, Any]] | None,
    stream: bool,
) -> dict[str, Any]:
    body: dict[str, Any] = {"model": model, "messages": messages, "stream": stream}
    if temperature is not None:
        body["temperature"] = temperature
    if max_tokens is not None:
        body["max_tokens"] = max_tokens
    if tools:
        body["tools"] = tools
    return body


def _raise_for_status(response: httpx.Response) -> None:
    if response.status_code in {301, 302, 303, 307, 308}:
        raise ValueError(
            "The provider returned a redirect. Redirects are not followed."
        )
    if response.status_code in {401, 403}:
        raise ValueError(
            "Authentication failed for the chat request. "
            "Check this provider's API key, or leave it empty when authentication is disabled."
        )
    if response.status_code >= 400:
        raise ValueError(f"The provider returned HTTP {response.status_code} for chat.")


def _assistant_message(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("The provider chat response was not a JSON object.")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("The provider chat response did not include a choice.")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise ValueError(
            "The provider chat response did not include an assistant message."
        )
    return message


def _ssrf_message(exc: SSRFProtectionError) -> str:
    text = redact_text(str(exc))
    return (
        "Langflow SSRF protection blocked the provider base URL. "
        "Literal loopback addresses such as 127.0.0.1 and localhost are allowed by default. "
        "A LAN or other private host must be added to LANGFLOW_SSRF_ALLOWED_HOSTS. "
        "Do not disable SSRF protection. "
        f"Details: {text}"
    )
