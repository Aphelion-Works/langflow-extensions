"""Chat wire protocol for a custom provider endpoint."""

from __future__ import annotations

PROTOCOL_OPENAI = "openai_compatible"
PROTOCOL_CLAUDE = "claude_compatible"
_VALID_PROTOCOLS = frozenset({PROTOCOL_OPENAI, PROTOCOL_CLAUDE})
ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_CLAUDE_AUTH_HEADER = "x-api-key"


class ProtocolError(ValueError):
    """The protocol name is not supported."""


def normalize_protocol(raw: object | None) -> str:
    """Return a supported protocol id. Missing values mean OpenAI-compatible."""
    if raw is None:
        return PROTOCOL_OPENAI
    if not isinstance(raw, str) or not raw.strip():
        return PROTOCOL_OPENAI
    text = raw.strip().lower().replace("-", "_")
    if text in {PROTOCOL_OPENAI, "openai"}:
        return PROTOCOL_OPENAI
    if text in {PROTOCOL_CLAUDE, "claude", "anthropic"}:
        return PROTOCOL_CLAUDE
    message = f"protocol must be openai_compatible or claude_compatible (got {raw!r})."
    raise ProtocolError(message)


def default_auth_header_name(protocol: str) -> str:
    """Return the default credential header for a protocol."""
    if normalize_protocol(protocol) == PROTOCOL_CLAUDE:
        return DEFAULT_CLAUDE_AUTH_HEADER
    return "Authorization"
