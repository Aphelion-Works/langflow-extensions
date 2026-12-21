"""Shared export, sync, and restore operations for CLI and HTTP API."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from langflow_sdk import Client

from lfx_agent_backups.config import DEFAULT_REGISTRY, BackupSettings
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.export import ExportResult, export_flows, write_provider_registry
from lfx_agent_backups.git_sync import GitSyncResult, sync_repository
from lfx_agent_backups.restore import RestoreResult, restore_flows


@dataclass(frozen=True)
class SyncOutcome:
    exports: list[ExportResult]
    git: GitSyncResult


def resolve_api_key(explicit: str | None = None) -> str:
    key = explicit or os.environ.get("LANGFLOW_API_KEY")
    if not key:
        raise BackupError(
            "Set LANGFLOW_API_KEY on the Langflow server (or pass --api-key). "
            "Export and restore use the HTTP API."
        )
    return key


def build_client(*, api_url: str, api_key: str | None = None) -> Client:
    return Client(base_url=api_url, api_key=resolve_api_key(api_key))


def run_export(
    client: Client,
    *,
    dest: Path,
    project: str | None,
    providers_source: Path | None = None,
) -> list[ExportResult]:
    results = export_flows(client, dest=dest, project=project)
    if providers_source is not None:
        write_provider_registry(
            source=providers_source,
            dest=dest / "providers" / "registry.json",
        )
    return results


def run_sync(
    client: Client,
    settings: BackupSettings,
) -> SyncOutcome:
    repo = settings.resolved_repo()
    flows_dir = settings.resolved_flows_dir(repo)
    exports = export_flows(client, dest=flows_dir, project=settings.project)
    provider_dest = repo / "providers" / "registry.json"
    write_provider_registry(
        source=settings.resolved_providers_registry(),
        dest=provider_dest,
    )
    stamp = datetime.now(UTC).replace(microsecond=0).isoformat()
    git = sync_repository(
        repo,
        paths=[flows_dir, provider_dest],
        message=f"backup: langflow export {stamp}",
        push=settings.push,
        remote=settings.remote,
        branch=settings.branch,
    )
    return SyncOutcome(exports=exports, git=git)


def run_restore(
    client: Client,
    *,
    source: Path,
    dry_run: bool,
) -> list[RestoreResult]:
    return restore_flows(client, source=source, dry_run=dry_run)


def default_providers_path() -> Path:
    return DEFAULT_REGISTRY
