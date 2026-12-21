"""Settings persistence tests."""

from __future__ import annotations

import json

import pytest
from lfx_agent_backups.config import BackupSettings, load_settings, save_settings
from lfx_agent_backups.errors import BackupError


def test_save_and_load_settings(tmp_path) -> None:
    path = tmp_path / "settings.json"
    settings = BackupSettings(repo=str(tmp_path / "git"), push=True, branch="main")
    save_settings(settings, path)
    loaded = load_settings(path)
    assert loaded is not None
    assert loaded.repo == settings.repo
    assert loaded.push is True
    assert loaded.branch == "main"


def test_load_missing_returns_none(tmp_path) -> None:
    assert load_settings(tmp_path / "missing.json") is None


def test_save_requires_repo(tmp_path) -> None:
    with pytest.raises(BackupError, match="Repo path"):
        save_settings(BackupSettings(repo="  "), tmp_path / "s.json")


def test_load_rejects_invalid_shape(tmp_path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps([1, 2]) + "\n", encoding="utf-8")
    with pytest.raises(BackupError, match="JSON object"):
        load_settings(path)
