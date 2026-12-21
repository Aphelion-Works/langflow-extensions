"""FastAPI routes for per-project agent backup UI (mounted under /api/v1/extensions)."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from lfx_agent_backups.config import BackupSettings
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.service import BackupService
from lfx_agent_backups.status_store import BackupStatus

router = APIRouter()


def _status_model(status: BackupStatus) -> BackupStatusModel:
    return BackupStatusModel(
        updated_at=status.updated_at,
        ok=status.ok,
        message=status.message,
        committed=status.committed,
        exports=[
            ExportLineModel(
                flow_id=line.flow_id,
                name=line.name,
                path=line.path,
                status=line.status,
            )
            for line in status.exports
        ],
        restores=status.restores,
        action=status.action,
    )


class BackupSettingsBody(BaseModel):
    repo: str = Field(min_length=1)
    flows_dir: str = "flows"
    providers_registry: str | None = None
    push: bool = False
    remote: str = "origin"
    branch: str | None = None
    api_url: str = "http://127.0.0.1:7860"


class BackupSettingsResponse(BaseModel):
    configured: bool
    project_id: str
    settings: BackupSettingsBody | None = None


class ExportLineModel(BaseModel):
    flow_id: str
    name: str
    path: str
    status: str


class BackupStatusModel(BaseModel):
    updated_at: str
    ok: bool
    message: str
    committed: bool | None = None
    exports: list[ExportLineModel] = Field(default_factory=list)
    restores: list[dict[str, str]] = Field(default_factory=list)
    action: str = "idle"


class BackupStatusResponse(BaseModel):
    project_id: str
    status: BackupStatusModel | None


class BackupActionResponse(BaseModel):
    ok: bool
    message: str
    status: BackupStatusModel


def _require_project_id(project_id: str) -> str:
    try:
        return str(UUID(project_id))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid project id; expected a UUID.",
        ) from exc


def _service(project_id: str) -> BackupService:
    pid = _require_project_id(project_id)
    try:
        return BackupService(pid)
    except BackupError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


def _http_error(exc: BackupError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    )


@router.get(
    "/projects/{project_id}/agent-backups",
    response_model=BackupSettingsResponse,
)
async def get_project_agent_backup_settings(
    project_id: str,
) -> BackupSettingsResponse:
    def _run() -> BackupSettingsResponse:
        service = _service(project_id)
        current = service.get_settings()
        pid = service.project_id
        if current is None:
            return BackupSettingsResponse(
                configured=False,
                project_id=pid,
                settings=None,
            )
        public = service.settings_public()
        public.pop("project", None)
        return BackupSettingsResponse(
            configured=True,
            project_id=pid,
            settings=BackupSettingsBody.model_validate(public),
        )

    return await asyncio.to_thread(_run)


@router.put(
    "/projects/{project_id}/agent-backups",
    response_model=BackupSettingsBody,
)
async def put_project_agent_backup_settings(
    project_id: str,
    body: BackupSettingsBody,
) -> BackupSettingsBody:
    def _run() -> BackupSettingsBody:
        service = _service(project_id)
        stored = service.put_settings(BackupSettings(**body.model_dump()))
        payload = asdict(stored)
        payload.pop("project", None)
        return BackupSettingsBody.model_validate(payload)

    return await asyncio.to_thread(_run)


@router.get(
    "/projects/{project_id}/agent-backups/status",
    response_model=BackupStatusResponse,
)
async def get_project_agent_backup_status(
    project_id: str,
) -> BackupStatusResponse:
    def _run() -> BackupStatusResponse:
        service = _service(project_id)
        raw = service.get_status()
        return BackupStatusResponse(
            project_id=service.project_id,
            status=_status_model(raw) if raw is not None else None,
        )

    return await asyncio.to_thread(_run)


@router.post(
    "/projects/{project_id}/agent-backups/sync",
    response_model=BackupActionResponse,
)
async def post_project_agent_backup_sync(
    project_id: str,
) -> BackupActionResponse:
    def _run() -> BackupActionResponse:
        service = _service(project_id)
        try:
            result = service.sync_now()
        except BackupError as exc:
            raise _http_error(exc) from exc
        return BackupActionResponse(
            ok=True,
            message=result.message,
            status=_status_model(result),
        )

    return await asyncio.to_thread(_run)


@router.post(
    "/projects/{project_id}/agent-backups/restore",
    response_model=BackupActionResponse,
)
async def post_project_agent_backup_restore(
    project_id: str,
    dry_run: bool = Query(default=True),
) -> BackupActionResponse:
    def _run() -> BackupActionResponse:
        service = _service(project_id)
        try:
            result = service.restore_now(dry_run=dry_run)
        except BackupError as exc:
            raise _http_error(exc) from exc
        return BackupActionResponse(
            ok=True,
            message=result.message,
            status=_status_model(result),
        )

    return await asyncio.to_thread(_run)


def error_detail(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, HTTPException):
        return {"detail": exc.detail}
    return {"detail": str(exc)}
