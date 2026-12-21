"""Export and provider registry tests."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from langflow_sdk.models import Flow
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.export import (
    export_flows,
    write_provider_registry,
)

FLOW_ID = UUID("11111111-1111-4111-8111-111111111111")


def _summary(name: str = "My Agent Flow", flow_id: UUID = FLOW_ID) -> SimpleNamespace:
    return SimpleNamespace(id=flow_id, name=name)


def test_write_provider_registry_missing_source(tmp_path: Path) -> None:
    dest = tmp_path / "providers" / "registry.json"
    assert write_provider_registry(source=None, dest=dest) is None
    assert not dest.exists()


def test_write_provider_registry_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "nope.json"
    dest = tmp_path / "out" / "registry.json"
    assert write_provider_registry(source=missing, dest=dest) is None


def test_write_provider_registry_rejects_non_object(tmp_path: Path) -> None:
    source = tmp_path / "registry.json"
    source.write_text("[1, 2]\n", encoding="utf-8")
    dest = tmp_path / "dest.json"
    with pytest.raises(BackupError, match="JSON object"):
        write_provider_registry(source=source, dest=dest)


def test_write_provider_registry_writes_sorted_json(tmp_path: Path) -> None:
    source = tmp_path / "registry.json"
    source.write_text(
        json.dumps({"zeta": 1, "alpha": {"nested": True}}),
        encoding="utf-8",
    )
    dest = tmp_path / "nested" / "registry.json"
    written = write_provider_registry(source=source, dest=dest)
    assert written == dest
    assert dest.read_text(encoding="utf-8").startswith('{\n  "alpha"')


def test_export_flows_creates_file(tmp_path: Path, sample_flow: Flow) -> None:
    client = MagicMock()
    client.list_flows.return_value = [_summary()]
    client.get_flow.return_value = sample_flow

    results = export_flows(client, dest=tmp_path)

    assert len(results) == 1
    assert results[0].status == "created"
    assert results[0].path.name == "My-Agent-Flow.json"
    assert results[0].path.exists()


def test_export_flows_unchanged_when_content_matches(
    tmp_path: Path, sample_flow: Flow
) -> None:
    client = MagicMock()
    client.list_flows.return_value = [_summary()]
    client.get_flow.return_value = sample_flow

    first = export_flows(client, dest=tmp_path)
    assert first[0].status == "created"

    second = export_flows(client, dest=tmp_path)
    assert second[0].status == "unchanged"


def test_export_flows_updated_when_content_differs(
    tmp_path: Path, sample_flow: Flow
) -> None:
    client = MagicMock()
    client.list_flows.return_value = [_summary()]
    client.get_flow.return_value = sample_flow
    export_flows(client, dest=tmp_path)

    path = tmp_path / "My-Agent-Flow.json"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    updated = export_flows(client, dest=tmp_path)
    assert updated[0].status == "updated"


def test_export_flows_filters_by_folder_id(tmp_path: Path, sample_flow: Flow) -> None:
    client = MagicMock()
    folder_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    client.list_flows.return_value = [
        SimpleNamespace(
            id=FLOW_ID,
            name="In project",
            folder_id=folder_id,
        ),
        SimpleNamespace(
            id=UUID("22222222-2222-4222-8222-222222222222"),
            name="Other",
            folder_id=UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
        ),
    ]
    client.get_flow.return_value = sample_flow

    results = export_flows(client, dest=tmp_path, project=str(folder_id))

    assert len(results) == 1
    client.get_flow.assert_called_once()


def test_export_flows_filters_by_project_name(
    tmp_path: Path, sample_flow: Flow
) -> None:
    client = MagicMock()
    client.list_flows.return_value = [
        _summary("Alpha project"),
        _summary("Other flow", UUID("22222222-2222-4222-8222-222222222222")),
    ]
    client.get_flow.return_value = sample_flow

    results = export_flows(client, dest=tmp_path, project="alpha")

    assert len(results) == 1
    client.get_flow.assert_called_once()


def test_export_flows_records_backup_error_per_flow(tmp_path: Path) -> None:
    client = MagicMock()
    client.list_flows.return_value = [_summary()]

    with patch(
        "lfx_agent_backups.export._export_one",
        side_effect=BackupError("export failed"),
    ):
        results = export_flows(client, dest=tmp_path)

    assert results[0].status == "error: export failed"


def test_safe_filename_sanitizes_special_characters(
    tmp_path: Path, sample_flow: Flow
) -> None:
    client = MagicMock()
    client.list_flows.return_value = [_summary("weird/name:flow!!!")]
    client.get_flow.return_value = sample_flow

    results = export_flows(client, dest=tmp_path)

    assert results[0].path.name == "weird-name-flow.json"


def test_safe_filename_fallback_for_blank_name(
    tmp_path: Path, sample_flow: Flow
) -> None:
    client = MagicMock()
    client.list_flows.return_value = [_summary("   ")]
    client.get_flow.return_value = sample_flow

    results = export_flows(client, dest=tmp_path)

    assert results[0].path.name == "flow.json"
