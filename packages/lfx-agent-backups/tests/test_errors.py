"""BackupError tests."""

from __future__ import annotations

from lfx_agent_backups.errors import BackupError


def test_backup_error_default_code() -> None:
    exc = BackupError("cannot continue")
    assert exc.code == 2
    assert str(exc) == "cannot continue"


def test_backup_error_custom_code() -> None:
    exc = BackupError("forbidden", code=7)
    assert exc.code == 7
