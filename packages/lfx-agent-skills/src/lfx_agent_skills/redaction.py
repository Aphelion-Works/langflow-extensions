"""Remove credential material from text before it leaves the package."""

from __future__ import annotations

_REDACTED = "[REDACTED]"


def fingerprint(token: str | None) -> str:
    """Return a short cache key for a token without storing the token."""

    if not token:
        return "public"
    import hashlib

    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


def redact(text: str, secrets: list[str | None]) -> str:
    """Replace each non-empty secret with a fixed placeholder."""

    redacted = text
    for secret in secrets:
        if secret and secret in redacted:
            redacted = redacted.replace(secret, _REDACTED)
    return redacted
