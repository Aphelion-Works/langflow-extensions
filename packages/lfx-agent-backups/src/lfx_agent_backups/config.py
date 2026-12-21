"""Persisted agent backup settings (no secrets)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

from lfx_agent_backups.errors import BackupError

DEFAULT_SETTINGS_DIR = Path.home() / ".langflow" / "agent-backups"
DEFAULT_SETTINGS_FILE = DEFAULT_SETTINGS_DIR / "settings.json"
PROJECT_SETTINGS_DIR = DEFAULT_SETTINGS_DIR / "projects"
DEFAULT_REGISTRY = Path.home() / ".langflow" / "custom-providers" / "registry.json"


@dataclass
class BackupSettings:
    """User-facing sync configuration stored on disk."""

    repo: str
    flows_dir: str = "flows"
    providers_registry: str | None = None
    project: str | None = None
    push: bool = False
    remote: str = "origin"
    branch: str | None = None
    api_url: str = "http://127.0.0.1:7860"

    def resolved_repo(self) -> Path:
        return Path(self.repo).expanduser().resolve()

    def resolved_flows_dir(self, repo: Path) -> Path:
        return (repo / self.flows_dir).resolve()

    def resolved_providers_registry(self) -> Path:
        raw = self.providers_registry or str(DEFAULT_REGISTRY)
        return Path(raw).expanduser().resolve()


def normalize_project_id(project_id: str) -> str:
    try:
        return str(UUID(project_id))
    except ValueError as exc:
        raise BackupError("Invalid project id; expected a UUID.") from exc


def project_settings_path(project_id: str) -> Path:
    pid = normalize_project_id(project_id)
    return PROJECT_SETTINGS_DIR / f"{pid}.json"


def project_status_path(project_id: str) -> Path:
    pid = normalize_project_id(project_id)
    return PROJECT_SETTINGS_DIR / f"{pid}.status.json"


def load_settings(path: Path = DEFAULT_SETTINGS_FILE) -> BackupSettings | None:
    if not path.is_file():
        return None
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise BackupError(f"Settings file {path} must be a JSON object.")
    if "repo" not in document or not str(document["repo"]).strip():
        raise BackupError(f"Settings file {path} is missing a repo path.")
    return BackupSettings(
        repo=str(document["repo"]),
        flows_dir=str(document.get("flows_dir", "flows")),
        providers_registry=document.get("providers_registry"),
        project=document.get("project"),
        push=bool(document.get("push", False)),
        remote=str(document.get("remote", "origin")),
        branch=document.get("branch"),
        api_url=str(document.get("api_url", "http://127.0.0.1:7860")),
    )


def save_settings(settings: BackupSettings, path: Path = DEFAULT_SETTINGS_FILE) -> None:
    if not settings.repo.strip():
        raise BackupError("Repo path is required.")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(settings)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
