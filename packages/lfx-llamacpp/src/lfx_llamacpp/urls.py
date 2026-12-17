"""Normalize a llama.cpp API root and build its model and chat URLs.

The configured root is used for both discovery and inference. A root that
already ends in ``/v1`` is not given a second ``/v1``, and a gateway prefix
before that segment is kept.
"""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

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
    """The configured llama.cpp API root cannot be used."""


def normalize_api_root(raw: str) -> str:
    """Return a canonical http(s) API root with no credentials.

    A value without a scheme, such as ``127.0.0.1:8080``, is treated as
    ``http://``. Trailing slashes are removed. Embedded usernames, passwords,
    fragments, and query strings are rejected.
    """
    if not isinstance(raw, str):
        raise ApiRootError("llama.cpp base URL must be a string.")
    text = raw.strip()
    if not text or any(
        character in text for character in ("\n", "\r", "\t", "\x00", " ")
    ):
        raise ApiRootError("llama.cpp base URL is empty or contains whitespace.")
    if "\\" in text:
        raise ApiRootError("llama.cpp base URL must not contain backslashes.")
    if "://" not in text:
        text = f"http://{text}"

    parts = urlsplit(text)
    scheme = parts.scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise ApiRootError("llama.cpp base URL must use http or https.")
    if parts.username is not None or parts.password is not None:
        raise ApiRootError("llama.cpp base URL must not include embedded credentials.")
    if parts.fragment:
        raise ApiRootError("llama.cpp base URL must not include a fragment.")
    if parts.query:
        keys = {
            item.split("=", 1)[0].lower() for item in parts.query.split("&") if item
        }
        if keys & _CREDENTIAL_QUERY_KEYS or any(not key for key in keys):
            raise ApiRootError(
                "llama.cpp base URL must not carry credentials in the query string."
            )
        raise ApiRootError("llama.cpp base URL must not include a query string.")
    if not parts.hostname:
        raise ApiRootError("llama.cpp base URL must include a host.")

    segments = [segment for segment in parts.path.split("/") if segment]
    if any(segment in {".", ".."} for segment in segments):
        raise ApiRootError("llama.cpp base URL must not contain path traversal.")

    path = f"/{'/'.join(segments)}" if segments else ""
    return urlunsplit((scheme, parts.netloc, path, "", "")).rstrip("/")


def ensure_v1_root(api_root: str) -> str:
    """Return the API root Langflow will pass to ChatOpenAI.

    Matches the manifest ``base_url_suffix`` of ``/v1``: append it only when
    the configured root does not already end in ``/v1``.
    """
    root = normalize_api_root(api_root)
    if root.endswith("/v1"):
        return root
    return f"{root}/v1"


def models_url(api_root: str) -> str:
    """Return ``<v1 root>/models`` for an OpenAI-compatible models list."""
    return f"{ensure_v1_root(api_root)}/models"


def chat_completions_url(api_root: str) -> str:
    """Return ``<v1 root>/chat/completions``."""
    return f"{ensure_v1_root(api_root)}/chat/completions"
