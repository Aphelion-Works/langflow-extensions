"""Commit backup changes without force-pushing or silent deletes."""

from __future__ import annotations

import shutil
import subprocess  # nosec B404
from dataclasses import dataclass
from pathlib import Path

from lfx_agent_backups.errors import BackupError


@dataclass(frozen=True)
class GitSyncResult:
    committed: bool
    message: str


def sync_repository(
    repo: Path,
    *,
    paths: list[Path],
    message: str,
    push: bool,
    remote: str = "origin",
    branch: str | None = None,
) -> GitSyncResult:
    if not (repo / ".git").is_dir():
        raise BackupError(f"Not a git repository: {repo}")
    status = _porcelain(repo)
    if any(line.startswith("UU ") for line in status.splitlines()):
        raise BackupError(
            "The backup repository has merge conflicts. Resolve them manually; "
            "this tool does not force-push or delete files."
        )
    relative = [_relative(repo, path) for path in paths if path.exists()]
    if not relative:
        return GitSyncResult(committed=False, message="No paths to sync.")
    _run(["add", "--", *relative], cwd=repo)
    diff = _run(["diff", "--cached", "--quiet"], cwd=repo, check=False)
    if diff.returncode == 0:
        return GitSyncResult(committed=False, message="No export changes to commit.")
    _run(["commit", "-m", message], cwd=repo)
    if push:
        args = ["push", remote]
        if branch:
            args.append(branch)
        _run(args, cwd=repo)
    return GitSyncResult(committed=True, message="Committed export changes.")


def _porcelain(repo: Path) -> str:
    completed = _run(
        ["status", "--porcelain"],
        cwd=repo,
        check=False,
        capture_output=True,
    )
    if completed.returncode != 0:
        raise BackupError("Could not read git status.")
    return completed.stdout or ""


def _relative(repo: Path, path: Path) -> str:
    resolved = path.resolve()
    base = repo.resolve()
    try:
        return str(resolved.relative_to(base))
    except ValueError as exc:
        raise BackupError(f"Path {path} is outside the repository.") from exc


def _git_executable() -> str:
    executable = shutil.which("git")
    if not executable:
        raise BackupError("git is not installed.")
    return executable


def _run(
    args: list[str],
    *,
    cwd: Path,
    check: bool = True,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    command = [_git_executable(), *args]
    completed = subprocess.run(  # nosec
        command,
        cwd=cwd,
        check=False,
        capture_output=capture_output,
        text=True,
    )
    if check and completed.returncode != 0:
        raise BackupError(f"Git command failed: {' '.join(command)}")
    return completed
