"""Git sync safety tests."""

from __future__ import annotations

import subprocess  # nosec B404
from pathlib import Path
from unittest.mock import patch

import pytest
from conftest import init_git_repo
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.git_sync import sync_repository


def test_commit_only_when_files_change(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    flows = repo / "flows"
    flows.mkdir()
    (flows / "agent.json").write_text("{}\n", encoding="utf-8")
    first = sync_repository(repo, paths=[flows], message="backup: test", push=False)
    assert first.committed
    second = sync_repository(repo, paths=[flows], message="backup: test", push=False)
    assert not second.committed


def test_sync_rejects_non_repository(tmp_path: Path) -> None:
    with pytest.raises(BackupError, match="Not a git repository"):
        sync_repository(tmp_path, paths=[tmp_path], message="x", push=False)


def test_sync_rejects_merge_conflicts(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    with patch(
        "lfx_agent_backups.git_sync._porcelain",
        return_value="UU flows/agent.json\n",
    ):
        with pytest.raises(BackupError, match="merge conflicts"):
            sync_repository(repo, paths=[repo], message="x", push=False)


def test_sync_skips_missing_paths(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    result = sync_repository(
        repo,
        paths=[repo / "missing"],
        message="backup",
        push=False,
    )
    assert not result.committed
    assert result.message == "No paths to sync."


def test_sync_push_commits_changes(tmp_path: Path) -> None:
    bare = tmp_path / "origin.git"
    bare.mkdir()
    subprocess.run(["git", "init", "--bare", "-q"], cwd=bare, check=True)  # nosec B603,B607
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    subprocess.run(  # nosec B603,B607
        ["git", "remote", "add", "origin", str(bare)],
        cwd=repo,
        check=True,
    )
    flows = repo / "flows"
    flows.mkdir()
    (flows / "agent.json").write_text("{}\n", encoding="utf-8")

    result = sync_repository(
        repo,
        paths=[flows],
        message="backup: with push",
        push=True,
        remote="origin",
        branch="main",
    )

    assert result.committed


def test_sync_rejects_path_outside_repository(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    outside = tmp_path / "outside.txt"
    outside.write_text("x\n", encoding="utf-8")
    with pytest.raises(BackupError, match="outside the repository"):
        sync_repository(repo, paths=[outside], message="x", push=False)


def test_sync_git_status_failure(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    with patch(
        "lfx_agent_backups.git_sync._run",
        return_value=subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout="",
            stderr="",
        ),
    ):
        with pytest.raises(BackupError, match="Could not read git status"):
            sync_repository(repo, paths=[repo], message="x", push=False)


def test_sync_missing_git_executable(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    flows = repo / "flows"
    flows.mkdir()
    (flows / "agent.json").write_text("{}\n", encoding="utf-8")
    with patch("lfx_agent_backups.git_sync.shutil.which", return_value=None):
        with pytest.raises(BackupError, match="git is not installed"):
            sync_repository(repo, paths=[flows], message="x", push=False)
