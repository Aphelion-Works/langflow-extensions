"""Pull flows from Langflow into a workspace directory."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from langflow_sdk import Client
from langflow_sdk.serialization import flow_to_json

from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.sanitize import assert_no_secret_keys, normalize_agent_flow

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class ExportResult:
    flow_id: str
    name: str
    path: Path
    status: str  # created | updated | unchanged | error


def export_flows(
    client: Client,
    *,
    dest: Path,
    project: str | None = None,
) -> list[ExportResult]:
    dest.mkdir(parents=True, exist_ok=True)
    flows = client.list_flows(get_all=True, remove_example_flows=True)
    if project:
        flows = [item for item in flows if _matches_project(item, project)]
    results: list[ExportResult] = []
    for summary in flows:
        flow_id = str(summary.id)
        try:
            results.append(
                _export_one(client, flow_id=flow_id, name=summary.name, dest=dest)
            )
        except BackupError as exc:
            results.append(
                ExportResult(
                    flow_id=flow_id,
                    name=summary.name,
                    path=dest / f"{flow_id}.json",
                    status=f"error: {exc}",
                )
            )
    return results


def write_provider_registry(
    *,
    source: Path | None,
    dest: Path,
) -> Path | None:
    if source is None or not source.is_file():
        return None
    document = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise BackupError("Provider registry must be a JSON object.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(document, indent=2, sort_keys=True) + "\n"
    dest.write_text(text, encoding="utf-8")
    return dest


def _export_one(client: Client, *, flow_id: str, name: str, dest: Path) -> ExportResult:
    flow = client.get_flow(UUID(flow_id))
    payload = flow.model_dump(mode="json")
    normalized = normalize_agent_flow(payload)
    assert_no_secret_keys(normalized)
    filename = f"{_safe_filename(name)}.json"
    path = dest / filename
    content = flow_to_json(normalized, indent=2) + "\n"
    status = "created"
    if path.exists() and path.read_text(encoding="utf-8") == content:
        status = "unchanged"
    elif path.exists():
        status = "updated"
    path.write_text(content, encoding="utf-8")
    return ExportResult(flow_id=flow_id, name=name, path=path, status=status)


def _safe_filename(name: str) -> str:
    cleaned = _SAFE.sub("-", name.strip()).strip("-") or "flow"
    return cleaned[:120]


def _matches_project(summary: object, project: str) -> bool:
    try:
        folder_id = UUID(project)
    except ValueError:
        needle = project.casefold()
        name = getattr(summary, "name", "")
        return needle in str(name).casefold()
    summary_folder = getattr(summary, "folder_id", None)
    if summary_folder is None:
        return False
    return str(summary_folder) == str(folder_id)
