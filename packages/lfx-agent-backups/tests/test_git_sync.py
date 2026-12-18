"""Git sync safety tests."""

from __future__ import annotations

import subprocess  # nosec B404
from pathlib import Path

from lfx_agent_backups.git_sync import sync_repository


def test_commit_only_when_files_change(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)  # nosec B603,B607
    subprocess.run(  # nosec B603,B607
        ["git", "config", "user.email", "backup@example.com"],
        cwd=repo,
        check=True,
    )
    subprocess.run(["git", "config", "user.name", "backup"], cwd=repo, check=True)  # nosec B603,B607
    flows = repo / "flows"
    flows.mkdir()
    (flows / "agent.json").write_text("{}\n", encoding="utf-8")
    first = sync_repository(repo, paths=[flows], message="backup: test", push=False)
    assert first.committed
    second = sync_repository(repo, paths=[flows], message="backup: test", push=False)
    assert not second.committed
