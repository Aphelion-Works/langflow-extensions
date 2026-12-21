"""HTTP API tests."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from conftest import init_git_repo
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langflow_sdk.models import Flow
from lfx_agent_backups.api import router

FLOW_ID = UUID("11111111-1111-4111-8111-111111111111")
PROJECT_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


def _url(suffix: str = "") -> str:
    return f"/extensions/projects/{PROJECT_ID}/agent-backups{suffix}"


@pytest.fixture
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("HOME", str(tmp_path))
    app = FastAPI()
    app.include_router(router, prefix="/extensions")
    return TestClient(app)


def test_settings_round_trip(api_client: TestClient) -> None:
    payload = {
        "repo": "/tmp/git-backup",
        "flows_dir": "flows",
        "push": False,
        "remote": "origin",
        "api_url": "http://127.0.0.1:7860",
    }
    put = api_client.put(_url(), json=payload)
    assert put.status_code == 200
    got = api_client.get(_url())
    assert got.status_code == 200
    body = got.json()
    assert body["configured"] is True
    assert body["project_id"] == PROJECT_ID
    assert body["settings"]["repo"] == payload["repo"]


def test_invalid_project_id_returns_422(api_client: TestClient) -> None:
    response = api_client.get("/extensions/projects/not-a-uuid/agent-backups")
    assert response.status_code == 422


def test_sync_endpoint(
    api_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGFLOW_API_KEY", "test-key")
    repo = tmp_path / "git"
    repo.mkdir()
    init_git_repo(repo)
    api_client.put(
        _url(),
        json={
            "repo": str(repo),
            "flows_dir": "flows",
            "push": False,
            "remote": "origin",
            "api_url": "http://127.0.0.1:7860",
        },
    )

    flow = Flow(id=FLOW_ID, name="Agent", data={"nodes": [], "edges": []})
    client = MagicMock()
    summary = SimpleNamespace(
        id=FLOW_ID,
        name="Agent",
        folder_id=UUID(PROJECT_ID),
    )
    client.list_flows.return_value = [summary]
    client.get_flow.return_value = flow

    with patch("lfx_agent_backups.service.build_client", return_value=client):
        response = api_client.post(_url("/sync"))

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    status = api_client.get(_url("/status"))
    assert status.status_code == 200
    assert status.json()["status"] is not None


def test_sync_without_settings_returns_400(api_client: TestClient) -> None:
    response = api_client.post(_url("/sync"))
    assert response.status_code == 400


def test_restore_dry_run_endpoint(
    api_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGFLOW_API_KEY", "test-key")
    repo = tmp_path / "git"
    flows = repo / "flows"
    flows.mkdir(parents=True)
    (flows / "agent.json").write_text(
        '{"id": "11111111-1111-4111-8111-111111111111", "name": "A", "data": {"nodes": [], "edges": []}}\n',
        encoding="utf-8",
    )
    api_client.put(
        _url(),
        json={
            "repo": str(repo),
            "flows_dir": "flows",
            "push": False,
            "remote": "origin",
            "api_url": "http://127.0.0.1:7860",
        },
    )
    with patch("lfx_agent_backups.service.build_client", return_value=MagicMock()):
        with patch("lfx_agent_backups.service.run_restore", return_value=[]):
            response = api_client.post(f"{_url('/restore')}?dry_run=true")
    assert response.status_code == 200
