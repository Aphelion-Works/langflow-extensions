"""Chat requests sent directly to the configured llama.cpp server.

Langflow's Language Model and Agent components do not call this module. They
construct ``ChatOpenAI`` from the provider manifest, which posts to the same
``/v1/chat/completions`` URL. These helpers exist so tests, and a manual
probe, can exercise that URL with the same root, timeout, and credential
rules without sending another provider's key.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import httpx
from lfx.base.models.provider_ssrf import ensure_credential_endpoint_allowed
from lfx.utils.ssrf_httpx import (
    ssrf_protected_httpx_client_kwargs_for_url,
    ssrf_safe_httpx_post,
)
from lfx.utils.ssrf_protection import SSRFProtectionError

from lfx_llamacpp.redaction import redact_text
from lfx_llamacpp.urls import ApiRootError, chat_completions_url

DEFAULT_CHAT_TIMEOUT_SECONDS = 60.0
UNAUTHENTICATED_PLACEHOLDER = "EMPTY"


def authorization_value(api_key: str | None, *, unauthenticated: bool) -> str | None:
    """Return the bearer value that should be sent, or None to send no header.

    An unauthenticated server still receives Langflow's non-secret placeholder
    when the call goes through ``get_llm``, because lfx 1.13.5 fills an empty
    optional key with ``EMPTY``. Direct probes can pass ``unauthenticated``
    to reproduce that. A configured key is sent as itself. ``OPENAI_API_KEY``
    is never read here.
    """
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
    temperature: float | None = None,
    max_tokens: int | None = None,
    tools: list[dict[str, Any]] | None = None,
    timeout: float = DEFAULT_CHAT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """POST one non-streaming chat completion and return the assistant message."""
    url = _chat_url(api_root)
    _refuse_env_credential(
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
            headers=_headers(api_key, unauthenticated=unauthenticated),
            json=body,
            timeout=timeout,
        )
    except SSRFProtectionError as exc:
        raise ValueError(redact_text(str(exc))) from exc
    except httpx.TimeoutException as exc:
        raise ValueError("The llama.cpp chat request timed out.") from exc
    except httpx.ConnectError as exc:
        raise ValueError("Could not connect to the llama.cpp server for chat.") from exc
    except httpx.RequestError as exc:
        raise ValueError(
            "The llama.cpp chat request failed before a response arrived."
        ) from exc
    _raise_for_status(response)
    try:
        payload = response.json()
    except ValueError as exc:
        raise ValueError(
            "The llama.cpp server returned a chat response that is not valid JSON."
        ) from exc
    return _assistant_message(payload)


def stream_chat(
    api_root: str,
    model: str,
    messages: list[dict[str, Any]],
    *,
    api_key: str | None = None,
    unauthenticated: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout: float = DEFAULT_CHAT_TIMEOUT_SECONDS,
) -> Iterator[str]:
    """Yield content deltas from a Server-Sent Events chat stream."""
    url = _chat_url(api_root)
    _refuse_env_credential(
        authorization_value(api_key, unauthenticated=unauthenticated), url
    )
    body = _request_body(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        tools=None,
        stream=True,
    )
    sync_kwargs, _async_kwargs = ssrf_protected_httpx_client_kwargs_for_url(url)
    client_kwargs = dict(sync_kwargs)
    client_kwargs["timeout"] = timeout
    client_kwargs.setdefault("follow_redirects", False)
    headers = _headers(api_key, unauthenticated=unauthenticated)
    try:
        with httpx.Client(**client_kwargs) as client:
            with client.stream("POST", url, headers=headers, json=body) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    raise ValueError(
                        "The llama.cpp server returned a redirect. Redirects are not followed."
                    )
                if response.status_code >= 400:
                    response.read()
                    raise ValueError(
                        f"The llama.cpp server returned HTTP {response.status_code} for chat."
                    )
                yield from iter_sse_content(response.iter_lines())
    except SSRFProtectionError as exc:
        raise ValueError(redact_text(str(exc))) from exc
    except httpx.TimeoutException as exc:
        raise ValueError("The llama.cpp chat stream timed out.") from exc
    except httpx.RequestError as exc:
        raise ValueError("The llama.cpp chat stream failed.") from exc


def iter_sse_content(lines: Iterator[str]) -> Iterator[str]:
    """Yield text deltas from OpenAI-style ``data:`` lines."""
    import json

    for line in lines:
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data:
            continue
        if data == "[DONE]":
            return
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


def _refuse_env_credential(api_key: str | None, url: str) -> None:
    if not api_key:
        return
    try:
        ensure_credential_endpoint_allowed(api_key, url, sdk_env_fallback=None)
    except ValueError as exc:
        raise ValueError(redact_text(str(exc))) from exc


def _chat_url(api_root: str) -> str:
    try:
        return chat_completions_url(api_root)
    except ApiRootError as exc:
        raise ValueError(str(exc)) from exc


def _headers(api_key: str | None, *, unauthenticated: bool) -> dict[str, str]:
    token = authorization_value(api_key, unauthenticated=unauthenticated)
    if token is None:
        return {}
    return {"Authorization": f"Bearer {token}"}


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
            "The llama.cpp server returned a redirect. Redirects are not followed."
        )
    if response.status_code in {401, 403}:
        raise ValueError(
            "Authentication failed for the llama.cpp chat request. Check LLAMACPP_API_KEY, "
            "or leave it empty when the server has authentication disabled."
        )
    if response.status_code >= 400:
        raise ValueError(
            f"The llama.cpp server returned HTTP {response.status_code} for chat."
        )


def _assistant_message(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("The llama.cpp chat response was not a JSON object.")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("The llama.cpp chat response did not include a choice.")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise ValueError(
            "The llama.cpp chat response did not include an assistant message."
        )
    return message
