"""FastAPI routes for Langflow settings UI (mounted under /api/v1/extensions)."""

from __future__ import annotations

import asyncio
from typing import Any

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
    project: str | None = None
    push: bool = False
    remote: str = "origin"
    branch: str | None = None
    api_url: str = "http://127.0.0.1:7860"


class BackupSettingsResponse(BaseModel):
    configured: bool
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
    status: BackupStatusModel | None


class BackupActionResponse(BaseModel):
    ok: bool
    message: str
    status: BackupStatusModel


def _service() -> BackupService:
    return BackupService()


def _http_error(exc: BackupError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    )


@router.get("/agent-backups", response_model=BackupSettingsResponse)
async def get_agent_backup_settings() -> BackupSettingsResponse:
    def _run() -> BackupSettingsResponse:
        service = _service()
        current = service.get_settings()
        if current is None:
            return BackupSettingsResponse(configured=False, settings=None)
        return BackupSettingsResponse(
            configured=True,
            settings=BackupSettingsBody.model_validate(
                service.settings_public(),
            ),
        )

    return await asyncio.to_thread(_run)


@router.put("/agent-backups", response_model=BackupSettingsBody)
async def put_agent_backup_settings(body: BackupSettingsBody) -> BackupSettingsBody:
    def _run() -> BackupSettingsBody:
        service = _service()
        service.put_settings(BackupSettings(**body.model_dump()))
        return BackupSettingsBody.model_validate(service.settings_public())

    return await asyncio.to_thread(_run)


@router.get("/agent-backups/status", response_model=BackupStatusResponse)
async def get_agent_backup_status() -> BackupStatusResponse:
    def _run() -> BackupStatusResponse:
        raw = _service().get_status()
        return BackupStatusResponse(
            status=_status_model(raw) if raw is not None else None,
        )

    return await asyncio.to_thread(_run)


@router.post("/agent-backups/sync", response_model=BackupActionResponse)
async def post_agent_backup_sync() -> BackupActionResponse:
    def _run() -> BackupActionResponse:
        service = _service()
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


@router.post("/agent-backups/restore", response_model=BackupActionResponse)
async def post_agent_backup_restore(
    dry_run: bool = Query(default=True),
) -> BackupActionResponse:
    def _run() -> BackupActionResponse:
        service = _service()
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
