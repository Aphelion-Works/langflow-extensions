"""Backup service for per-project HTTP API and UI."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from lfx_agent_backups.config import (
    BackupSettings,
    load_settings,
    normalize_project_id,
    project_settings_path,
    project_status_path,
    save_settings,
)
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.operations import build_client, run_restore, run_sync
from lfx_agent_backups.status_store import (
    BackupStatus,
    ExportLine,
    load_status,
    save_status,
    stamp_now,
)


class BackupService:
    """Coordinates per-project settings, status, and sync/restore operations."""

    def __init__(
        self,
        project_id: str,
        *,
        settings_path: Path | None = None,
        status_path: Path | None = None,
    ) -> None:
        self._project_id = normalize_project_id(project_id)
        self._settings_path = settings_path or project_settings_path(self._project_id)
        self._status_path = status_path or project_status_path(self._project_id)

    @property
    def project_id(self) -> str:
        return self._project_id

    def get_settings(self) -> BackupSettings | None:
        return load_settings(self._settings_path)

    def put_settings(self, settings: BackupSettings) -> BackupSettings:
        settings.project = self._project_id
        save_settings(settings, self._settings_path)
        return settings

    def get_status(self) -> BackupStatus | None:
        return load_status(self._status_path)

    def sync_now(self, *, api_key: str | None = None) -> BackupStatus:
        settings = self.get_settings()
        if settings is None:
            raise BackupError("Configure a Git repository path before syncing.")
        settings.project = self._project_id
        client = build_client(api_url=settings.api_url, api_key=api_key)
        try:
            outcome = run_sync(client, settings)
        except BackupError as exc:
            status = BackupStatus(
                updated_at=stamp_now(),
                ok=False,
                message=str(exc),
                action="sync",
            )
            save_status(status, self._status_path)
            raise
        exports = [
            ExportLine(
                flow_id=item.flow_id,
                name=item.name,
                path=str(item.path),
                status=item.status,
            )
            for item in outcome.exports
        ]
        status = BackupStatus(
            updated_at=stamp_now(),
            ok=True,
            message=outcome.git.message,
            committed=outcome.git.committed,
            exports=exports,
            action="sync",
        )
        save_status(status, self._status_path)
        return status

    def restore_now(self, *, dry_run: bool, api_key: str | None = None) -> BackupStatus:
        settings = self.get_settings()
        if settings is None:
            raise BackupError("Configure a Git repository path before restoring.")
        source = settings.resolved_flows_dir(settings.resolved_repo())
        client = build_client(api_url=settings.api_url, api_key=api_key)
        try:
            results = run_restore(client, source=source, dry_run=dry_run)
        except BackupError as exc:
            status = BackupStatus(
                updated_at=stamp_now(),
                ok=False,
                message=str(exc),
                action="restore",
            )
            save_status(status, self._status_path)
            raise
        restores = [
            {
                "flow_id": item.flow_id,
                "path": str(item.path),
                "status": item.status,
            }
            for item in results
        ]
        status = BackupStatus(
            updated_at=stamp_now(),
            ok=True,
            message="dry-run finished" if dry_run else "restore finished",
            restores=restores,
            action="restore",
        )
        save_status(status, self._status_path)
        return status

    def settings_public(self) -> dict[str, object]:
        current = self.get_settings()
        return asdict(current) if current else {}
