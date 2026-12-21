"""Backup service tests."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from conftest import init_git_repo
from langflow_sdk.models import Flow
from lfx_agent_backups.config import BackupSettings
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.service import BackupService

FLOW_ID = UUID("11111111-1111-4111-8111-111111111111")


def test_sync_persists_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "git"
    repo.mkdir()
    init_git_repo(repo)
    settings_path = tmp_path / "settings.json"
    status_path = tmp_path / "status.json"
    service = BackupService(settings_path=settings_path, status_path=status_path)
    service.put_settings(
        BackupSettings(
            repo=str(repo),
            api_url="http://127.0.0.1:7860",
        )
    )
    monkeypatch.setenv("LANGFLOW_API_KEY", "test-key")

    flow = Flow(id=FLOW_ID, name="Agent", data={"nodes": [], "edges": []})
    client = MagicMock()
    summary = SimpleNamespace(id=FLOW_ID, name="Agent")
    client.list_flows.return_value = [summary]
    client.get_flow.return_value = flow

    with patch("lfx_agent_backups.service.build_client", return_value=client):
        status = service.sync_now()

    assert status.ok is True
    assert status.committed is True
    reloaded = service.get_status()
    assert reloaded is not None
    assert reloaded.message == status.message


def test_restore_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "git"
    flows = repo / "flows"
    flows.mkdir(parents=True)
    (flows / "agent.json").write_text(
        '{"id": "11111111-1111-4111-8111-111111111111", "name": "A", "data": {"nodes": [], "edges": []}}\n',
        encoding="utf-8",
    )
    service = BackupService(
        settings_path=tmp_path / "settings.json",
        status_path=tmp_path / "status.json",
    )
    service.put_settings(
        BackupSettings(repo=str(repo), api_url="http://127.0.0.1:7860")
    )
    monkeypatch.setenv("LANGFLOW_API_KEY", "test-key")
    client = MagicMock()
    with patch("lfx_agent_backups.service.build_client", return_value=client):
        with patch(
            "lfx_agent_backups.service.run_restore",
            return_value=[],
        ):
            status = service.restore_now(dry_run=True)
    assert status.ok is True
    assert status.action == "restore"


def test_sync_without_settings_raises(tmp_path: Path) -> None:
    service = BackupService(
        settings_path=tmp_path / "settings.json",
        status_path=tmp_path / "status.json",
    )
    with pytest.raises(BackupError, match="Configure a Git"):
        service.sync_now()
