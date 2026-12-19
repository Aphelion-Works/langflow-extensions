"""Remove credential material from diagnostic text."""

from __future__ import annotations

import re

_BEARER = re.compile(r"(?i)\bBearer\s+\S+")
_ASSIGNED_SECRET = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|secret|token)\b(\s*[=:]\s*)(\S+)"
)
_AUTHORIZATION_EQUALS = re.compile(r"(?i)\b(authorization)(\s*=\s*)(\S+)")


def redact_text(value: str) -> str:
    """Replace bearer tokens and assigned secrets with a fixed marker.

    The marker stays in the message so the reader can see that a credential
    was present. The credential value does not. ``Authorization: Bearer …``
    is handled by the bearer pattern so the scheme word is not eaten as the secret.
    """
    redacted = _BEARER.sub("Bearer [redacted]", value)
    redacted = _ASSIGNED_SECRET.sub(r"\1\2[redacted]", redacted)
    return _AUTHORIZATION_EQUALS.sub(r"\1\2[redacted]", redacted)
