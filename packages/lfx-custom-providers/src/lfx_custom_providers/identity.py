"""Stable provider identity. Display labels are not part of the identity."""

from __future__ import annotations

import re
import secrets

PROVIDER_ID_RE = re.compile(r"^local\.compat\.([0-9a-f]{8})$")
VARIABLE_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
CANONICAL_PREFIX = "Custom OpenAI "
# A denial-of-service bound, not a product slot limit.
MAX_PROVIDERS = 500
_NAME_MAX = 120
_BUILTIN_NAMES = frozenset(
    {
        "anthropic",
        "llama.cpp",
        "m0 compat spike",
        "ollama",
        "openai",
        "openai compatible",
    }
)


class IdentityError(ValueError):
    """A provider name or id cannot be used."""


def new_suffix() -> str:
    """Return 8 lowercase hex characters."""
    return secrets.token_hex(4)


def provider_id_for(suffix: str) -> str:
    provider_id = f"local.compat.{suffix}"
    if PROVIDER_ID_RE.fullmatch(provider_id) is None:
        raise IdentityError("Provider id is not a local.compat id.")
    return provider_id


def canonical_name_for(suffix: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{8}", suffix):
        raise IdentityError("Provider suffix must be 8 lowercase hex characters.")
    return f"{CANONICAL_PREFIX}{suffix}"


def variable_keys_for(suffix: str) -> tuple[str, str]:
    if not re.fullmatch(r"[0-9a-f]{8}", suffix):
        raise IdentityError("Provider suffix must be 8 lowercase hex characters.")
    token = suffix.upper()
    return (f"LF_CUSTOM_{token}_BASE_URL", f"LF_CUSTOM_{token}_API_KEY")


def enabled_variable_key_for(suffix: str) -> str:
    """Langflow credential that marks a fixed-endpoint provider as configured."""
    if not re.fullmatch(r"[0-9a-f]{8}", suffix):
        raise IdentityError("Provider suffix must be 8 lowercase hex characters.")
    token = suffix.upper()
    return f"LF_CUSTOM_{token}_ENABLED"


def suffix_from_provider_id(provider_id: str) -> str:
    match = PROVIDER_ID_RE.fullmatch(provider_id)
    if match is None:
        raise IdentityError("Provider id must look like local.compat.<8 hex>.")
    return match.group(1)


def validate_display_name(name: str, *, taken: set[str]) -> str:
    """Return a stripped display name, or raise IdentityError."""
    if not isinstance(name, str):
        raise IdentityError("Display name must be a string.")
    cleaned = name.strip()
    if not cleaned or len(cleaned) > _NAME_MAX:
        raise IdentityError("Display name must be 1 to 120 characters.")
    if any(character in cleaned for character in ("\n", "\r", "\t", "\x00")):
        raise IdentityError("Display name must not contain control characters.")
    folded = cleaned.casefold()
    if folded in _BUILTIN_NAMES:
        raise IdentityError("Display name collides with a built-in Langflow provider.")
    if folded in taken:
        raise IdentityError("Display name is already used by another provider.")
    return cleaned
