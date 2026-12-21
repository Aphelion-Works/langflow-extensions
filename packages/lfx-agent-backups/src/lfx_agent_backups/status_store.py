"""Last backup run status for per-project UI and CLI."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from lfx_agent_backups.config import DEFAULT_SETTINGS_DIR

DEFAULT_STATUS_FILE = DEFAULT_SETTINGS_DIR / "last-status.json"


@dataclass
class ExportLine:
    flow_id: str
    name: str
    path: str
    status: str


@dataclass
class BackupStatus:
    updated_at: str
    ok: bool
    message: str
    committed: bool | None = None
    exports: list[ExportLine] = field(default_factory=list)
    restores: list[dict[str, str]] = field(default_factory=list)
    action: str = "idle"


def load_status(path: Path = DEFAULT_STATUS_FILE) -> BackupStatus | None:
    if not path.is_file():
        return None
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        return None
    exports = [
        ExportLine(**item)
        for item in document.get("exports", [])
        if isinstance(item, dict)
    ]
    return BackupStatus(
        updated_at=str(document.get("updated_at", "")),
        ok=bool(document.get("ok", False)),
        message=str(document.get("message", "")),
        committed=document.get("committed"),
        exports=exports,
        restores=list(document.get("restores", [])),
        action=str(document.get("action", "idle")),
    )


def save_status(status: BackupStatus, path: Path = DEFAULT_STATUS_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(status)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def stamp_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()
