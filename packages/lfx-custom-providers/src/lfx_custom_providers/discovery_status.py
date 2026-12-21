"""Last live-discovery failure per provider canonical name (for Model providers UI)."""

from __future__ import annotations

_DISCOVERY_ERRORS: dict[str, str] = {}

_ACTIVATE_API_KEY_PLACEHOLDERS = frozenset(
    {
        "http://localhost:11434",
        "http://127.0.0.1:11434",
    }
)


def record_discovery_error(provider: str, message: str) -> None:
    if provider and message.strip():
        _DISCOVERY_ERRORS[provider] = message.strip()


def discovery_error_for(provider: str) -> str | None:
    return _DISCOVERY_ERRORS.get(provider)


def clear_discovery_error(provider: str) -> None:
    _DISCOVERY_ERRORS.pop(provider, None)


def is_activate_api_key_placeholder(variable_key: str, value: str | None) -> bool:
    """True when Activate stored a base-URL placeholder in an API key variable."""
    if not value or not variable_key.endswith("_API_KEY"):
        return False
    return value.strip() in _ACTIVATE_API_KEY_PLACEHOLDERS
