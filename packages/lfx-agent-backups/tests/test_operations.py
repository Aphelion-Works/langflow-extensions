"""Operations helper tests."""

from __future__ import annotations

import pytest
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.operations import resolve_api_key


def test_resolve_api_key_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFLOW_API_KEY", "test-key")
    assert resolve_api_key() == "test-key"


def test_resolve_api_key_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LANGFLOW_API_KEY", raising=False)
    with pytest.raises(BackupError, match="LANGFLOW_API_KEY"):
        resolve_api_key()
