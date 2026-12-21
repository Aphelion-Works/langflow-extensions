"""Restore flow tests."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.restore import restore_flows

FLOW_ID = "11111111-1111-4111-8111-111111111111"


def _flow_document(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": FLOW_ID,
        "name": "Restored",
        "description": "from git",
        "data": {"nodes": [], "edges": []},
    }
    base.update(overrides)
    return base


def test_restore_flows_requires_json_files(tmp_path: Path) -> None:
    client = MagicMock()
    with pytest.raises(BackupError, match="No flow JSON"):
        restore_flows(client, source=tmp_path)


def test_restore_flows_rejects_non_object(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("[1]\n", encoding="utf-8")
    client = MagicMock()
    with pytest.raises(BackupError, match="not a flow object"):
        restore_flows(client, source=tmp_path)


def test_restore_flows_requires_string_id(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"id": 1, "name": "x"}), encoding="utf-8")
    client = MagicMock()
    with pytest.raises(BackupError, match="missing a string id"):
        restore_flows(client, source=tmp_path)


def test_restore_flows_rejects_forbidden_keys(tmp_path: Path) -> None:
    path = tmp_path / "secret.json"
    path.write_text(
        json.dumps(_flow_document(nested={"api_key": "nope"})), encoding="utf-8"
    )
    client = MagicMock()
    with pytest.raises(ValueError, match="forbidden key"):
        restore_flows(client, source=tmp_path)


def test_restore_flows_dry_run(tmp_path: Path) -> None:
    path = tmp_path / "agent.json"
    path.write_text(json.dumps(_flow_document()), encoding="utf-8")
    client = MagicMock()

    results = restore_flows(client, source=tmp_path, dry_run=True)

    assert len(results) == 1
    assert results[0].status == "dry-run"
    assert results[0].flow_id == FLOW_ID
    client.upsert_flow.assert_not_called()


def test_restore_flows_upsert_created(tmp_path: Path) -> None:
    path = tmp_path / "agent.json"
    path.write_text(json.dumps(_flow_document()), encoding="utf-8")
    client = MagicMock()
    client.upsert_flow.return_value = (None, True)

    results = restore_flows(client, source=tmp_path)

    assert results[0].status == "created"
    client.upsert_flow.assert_called_once()
    assert client.upsert_flow.call_args.args[0] == UUID(FLOW_ID)


def test_restore_flows_upsert_updated(tmp_path: Path) -> None:
    path = tmp_path / "agent.json"
    path.write_text(json.dumps(_flow_document()), encoding="utf-8")
    client = MagicMock()
    client.upsert_flow.return_value = (None, False)

    results = restore_flows(client, source=tmp_path)

    assert results[0].status == "updated"
