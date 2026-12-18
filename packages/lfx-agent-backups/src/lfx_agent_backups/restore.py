"""Restore flows from Git into Langflow (explicit, user-triggered)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from langflow_sdk import Client
from langflow_sdk.models import FlowCreate

from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.sanitize import assert_no_secret_keys


@dataclass(frozen=True)
class RestoreResult:
    path: Path
    flow_id: str
    status: str


def restore_flows(
    client: Client,
    *,
    source: Path,
    dry_run: bool = False,
) -> list[RestoreResult]:
    files = sorted(source.glob("*.json"))
    if not files:
        raise BackupError(f"No flow JSON files in {source}.")
    results: list[RestoreResult] = []
    for path in files:
        results.append(_restore_one(client, path=path, dry_run=dry_run))
    return results


def _restore_one(client: Client, *, path: Path, dry_run: bool) -> RestoreResult:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise BackupError(f"{path} is not a flow object.")
    assert_no_secret_keys(document)
    flow_id = document.get("id")
    if not isinstance(flow_id, str):
        raise BackupError(f"{path} is missing a string id.")
    allowed = set(FlowCreate.model_fields.keys())
    payload = {key: document[key] for key in allowed if key in document}
    create = FlowCreate.model_validate(payload)
    if dry_run:
        return RestoreResult(path=path, flow_id=flow_id, status="dry-run")
    _, created = client.upsert_flow(UUID(flow_id), create)
    status = "created" if created else "updated"
    return RestoreResult(path=path, flow_id=flow_id, status=status)
