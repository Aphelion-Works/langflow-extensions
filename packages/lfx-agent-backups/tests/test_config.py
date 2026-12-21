"""Settings persistence tests."""

from __future__ import annotations

import json

import pytest
from lfx_agent_backups.config import (
    BackupSettings,
    load_settings,
    project_settings_path,
    project_status_path,
    save_settings,
)
from lfx_agent_backups.errors import BackupError

PROJECT_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


def test_save_and_load_settings(tmp_path) -> None:
    path = tmp_path / "settings.json"
    settings = BackupSettings(repo=str(tmp_path / "git"), push=True, branch="main")
    save_settings(settings, path)
    loaded = load_settings(path)
    assert loaded is not None
    assert loaded.repo == settings.repo


def test_project_paths_use_uuid_filenames(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    settings = project_settings_path(PROJECT_ID)
    status = project_status_path(PROJECT_ID)
    assert settings.name == f"{PROJECT_ID}.json"
    assert status.name == f"{PROJECT_ID}.status.json"


def test_load_missing_returns_none(tmp_path) -> None:
    assert load_settings(tmp_path / "missing.json") is None


def test_save_rejects_empty_repo(tmp_path) -> None:
    with pytest.raises(BackupError, match="Repo path"):
        save_settings(BackupSettings(repo="  "), tmp_path / "s.json")


def test_load_invalid_shape_raises(tmp_path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("[]\n", encoding="utf-8")
    with pytest.raises(BackupError, match="JSON object"):
        load_settings(path)


def test_normalize_project_id_rejects_garbage() -> None:
    from lfx_agent_backups.config import normalize_project_id

    with pytest.raises(BackupError, match="Invalid project id"):
        normalize_project_id("not-uuid")