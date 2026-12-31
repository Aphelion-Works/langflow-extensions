"""Diagnostic redaction."""

from __future__ import annotations

from lfx_llamacpp.redaction import redact_text


def test_bearer_and_assigned_secrets_are_removed() -> None:
    text = "Authorization: Bearer aaaaaaaaaa failed, api_key=aaaaaaaaaa"
    redacted = redact_text(text)
    assert "aaaaaaaaaa" not in redacted
    assert "Bearer [redacted]" in redacted
    assert "api_key=[redacted]" in redacted


def test_ordinary_status_text_is_kept() -> None:
    assert redact_text("HTTP 404 for the models list") == "HTTP 404 for the models list"
