"""Sanitization tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from lfx_agent_backups.sanitize import assert_no_secret_keys, normalize_agent_flow

FIXTURE = Path(__file__).parent / "fixtures" / "flow_with_secret.json"


def test_normalize_strips_secrets_and_volatile() -> None:
    flow = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cleaned = normalize_agent_flow(flow)
    assert "updated_at" not in cleaned
    assert "session_id" not in cleaned
    template = cleaned["data"]["nodes"][0]["data"]["node"]["template"]["openai_api_key"]
    assert template.get("value") in ("", None)
    assert_no_secret_keys(cleaned)


def test_forbidden_key_detection() -> None:
    with pytest.raises(ValueError, match="api_key"):
        assert_no_secret_keys({"nested": {"api_key": "x"}})


def test_forbidden_key_in_list_path() -> None:
    with pytest.raises(ValueError, match="items\\[1\\].token"):
        assert_no_secret_keys({"items": ["ok", {"token": "secret"}]}, path="root")
