"""Status store tests."""

from __future__ import annotations

from lfx_agent_backups.status_store import (
    BackupStatus,
    ExportLine,
    load_status,
    save_status,
)


def test_status_round_trip(tmp_path) -> None:
    path = tmp_path / "status.json"
    original = BackupStatus(
        updated_at="2026-12-21T12:00:00+00:00",
        ok=True,
        message="Committed export changes.",
        committed=True,
        exports=[
            ExportLine(
                flow_id="id",
                name="Agent",
                path="/tmp/agent.json",
                status="created",
            )
        ],
        action="sync",
    )
    save_status(original, path)
    loaded = load_status(path)
    assert loaded is not None
    assert loaded.message == original.message
    assert loaded.exports[0].name == "Agent"
