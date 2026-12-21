"""Normalize API roots and build protocol-specific request URLs."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from lfx_custom_providers.protocol import (
    PROTOCOL_CLAUDE,
    PROTOCOL_OPENAI,
    normalize_protocol,
)

_ALLOWED_SCHEMES = frozenset({"http", "https"})
_CREDENTIAL_QUERY_KEYS = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "key",
        "secret",
        "token",
    }
)


class ApiRootError(ValueError):
    """The configured API root cannot be used."""


def normalize_api_root(raw: str) -> str:
    """Return a canonical http(s) API root with no credentials.

    A value without a scheme, such as ``127.0.0.1:8000``, is treated as
    ``http://``. Trailing slashes are removed. Embedded usernames, passwords,
    fragments, and query strings are rejected.
    """
    if not isinstance(raw, str):
        raise ApiRootError("Provider base URL must be a string.")
    text = raw.strip()
    if not text or any(
        character in text for character in ("\n", "\r", "\t", "\x00", " ")
    ):
        raise ApiRootError("Provider base URL is empty or contains whitespace.")
    if "\\" in text:
        raise ApiRootError("Provider base URL must not contain backslashes.")
    if "://" not in text:
        text = f"http://{text}"

    parts = urlsplit(text)
    scheme = parts.scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise ApiRootError("Provider base URL must use http or https.")
    if parts.username is not None or parts.password is not None:
        raise ApiRootError("Provider base URL must not include embedded credentials.")
    if parts.fragment:
        raise ApiRootError("Provider base URL must not include a fragment.")
    if parts.query:
        keys = {
            item.split("=", 1)[0].lower() for item in parts.query.split("&") if item
        }
        if keys & _CREDENTIAL_QUERY_KEYS or any(not key for key in keys):
            raise ApiRootError(
                "Provider base URL must not carry credentials in the query string."
            )
        raise ApiRootError("Provider base URL must not include a query string.")
    if not parts.hostname:
        raise ApiRootError("Provider base URL must include a host.")

    segments = [segment for segment in parts.path.split("/") if segment]
    if any(segment in {".", ".."} for segment in segments):
        raise ApiRootError("Provider base URL must not contain path traversal.")

    path = f"/{'/'.join(segments)}" if segments else ""
    return urlunsplit((scheme, parts.netloc, path, "", "")).rstrip("/")


def ensure_v1_root(api_root: str) -> str:
    """Append ``/v1`` only when the root does not already end in ``/v1``."""
    root = normalize_api_root(api_root)
    if root.endswith("/v1"):
        return root
    return f"{root}/v1"


def models_url(api_root: str) -> str:
    """Return ``<v1 root>/models``."""
    return f"{ensure_v1_root(api_root)}/models"


def chat_completions_url(api_root: str) -> str:
    """Return ``<v1 root>/chat/completions``."""
    return f"{ensure_v1_root(api_root)}/chat/completions"


def messages_url(api_root: str) -> str:
    """Return ``<v1 root>/messages`` for Claude-compatible servers."""
    return f"{ensure_v1_root(api_root)}/messages"


def chat_url(api_root: str, protocol: str = PROTOCOL_OPENAI) -> str:
    """Return the chat endpoint for the configured protocol."""
    if normalize_protocol(protocol) == PROTOCOL_CLAUDE:
        return messages_url(api_root)
    return chat_completions_url(api_root)
