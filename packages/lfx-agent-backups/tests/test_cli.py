"""CLI entrypoint tests."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from lfx_agent_backups.cli import main
from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.export import ExportResult
from lfx_agent_backups.git_sync import GitSyncResult
from lfx_agent_backups.restore import RestoreResult

FLOW_ID = "11111111-1111-4111-8111-111111111111"
API = ["--api-key", "test-key"]


def test_main_prints_backup_error(capsys: pytest.CaptureFixture[str]) -> None:
    with patch(
        "lfx_agent_backups.cli._export",
        side_effect=BackupError("failed", code=5),
    ):
        code = main([*API, "export", "--dest", "/tmp/out"])

    captured = capsys.readouterr()
    assert code == 5
    assert "failed" in captured.err


def test_export_requires_api_key(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("LANGFLOW_API_KEY", raising=False)
    code = main(["export", "--dest", "/tmp/out"])

    captured = capsys.readouterr()
    assert code == 2
    assert "LANGFLOW_API_KEY" in captured.err


@patch("lfx_agent_backups.cli.write_provider_registry")
@patch("lfx_agent_backups.cli.Client")
@patch("lfx_agent_backups.cli.export_flows")
def test_export_command(
    export_flows: MagicMock,
    client_cls: MagicMock,
    write_registry: MagicMock,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    dest = tmp_path / "flows"
    export_flows.return_value = [
        ExportResult(
            flow_id=FLOW_ID,
            name="Agent",
            path=dest / "Agent.json",
            status="created",
        )
    ]

    code = main(
        [
            *API,
            "export",
            "--dest",
            str(dest),
            "--providers",
            str(tmp_path / "registry.json"),
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert "created" in captured.out
    client_cls.assert_called_once_with(
        base_url="http://127.0.0.1:7860",
        api_key="test-key",
    )
    export_flows.assert_called_once()
    write_registry.assert_called_once()


@patch("lfx_agent_backups.cli.write_provider_registry")
@patch("lfx_agent_backups.cli.Client")
@patch("lfx_agent_backups.cli.export_flows")
@patch("lfx_agent_backups.cli.sync_repository")
def test_sync_command(
    sync_repository: MagicMock,
    export_flows: MagicMock,
    client_cls: MagicMock,
    write_registry: MagicMock,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from conftest import init_git_repo

    repo = tmp_path / "repo"
    repo.mkdir()
    init_git_repo(repo)
    flows = repo / "flows"
    flows.mkdir()
    (flows / "agent.json").write_text("{}\n", encoding="utf-8")
    registry = tmp_path / "registry.json"
    registry.write_text("{}\n", encoding="utf-8")

    sync_repository.return_value = GitSyncResult(
        committed=True,
        message="Committed export changes.",
    )

    code = main(
        [
            *API,
            "sync",
            "--repo",
            str(repo),
            "--providers",
            str(registry),
            "--push",
            "--remote",
            "origin",
            "--branch",
            "main",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert "Committed export changes." in captured.out
    export_flows.assert_called_once()
    write_registry.assert_called_once()
    sync_repository.assert_called_once()
    assert sync_repository.call_args.kwargs["push"] is True
    assert sync_repository.call_args.kwargs["branch"] == "main"


@patch("lfx_agent_backups.cli.Client")
@patch("lfx_agent_backups.cli.restore_flows")
def test_restore_command(
    restore_flows: MagicMock,
    client_cls: MagicMock,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = tmp_path / "flows"
    source.mkdir()
    restore_flows.return_value = [
        RestoreResult(path=source / "a.json", flow_id=FLOW_ID, status="dry-run")
    ]

    code = main([*API, "restore", "--source", str(source), "--dry-run"])

    captured = capsys.readouterr()
    assert code == 0
    assert "dry-run" in captured.out
    restore_flows.assert_called_once_with(
        client_cls.return_value,
        source=source,
        dry_run=True,
    )


@patch("urllib.request.urlopen")
def test_doctor_success_with_api_key(
    urlopen: MagicMock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    payload = {"version": "1.0.0"}
    response = MagicMock()
    response.read.return_value = json.dumps(payload).encode("utf-8")
    response.__enter__.return_value = response
    urlopen.return_value = response

    code = main([*API, "doctor"])

    captured = capsys.readouterr()
    assert code == 0
    assert '"version": "1.0.0"' in captured.out


@patch("urllib.request.urlopen")
def test_doctor_warns_when_api_key_missing(
    urlopen: MagicMock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    payload = {"version": "1.0.0"}
    response = MagicMock()
    response.read.return_value = json.dumps(payload).encode("utf-8")
    response.__enter__.return_value = response
    urlopen.return_value = response

    code = main(["doctor"])

    captured = capsys.readouterr()
    assert code == 1
    assert "LANGFLOW_API_KEY is not set" in captured.err


@patch("urllib.request.urlopen", side_effect=OSError("connection refused"))
def test_doctor_unreachable(
    _urlopen: MagicMock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main([*API, "doctor"])

    captured = capsys.readouterr()
    assert code == 2
    assert "Backend not reachable" in captured.err


@patch("urllib.request.urlopen")
def test_doctor_invalid_json(
    urlopen: MagicMock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    response = MagicMock()
    response.read.return_value = b"not-json"
    response.__enter__.return_value = response
    urlopen.return_value = response

    code = main([*API, "doctor"])

    captured = capsys.readouterr()
    assert code == 2
    assert "Backend not reachable" in captured.err


def test_cli_module_entrypoint() -> None:
    import lfx_agent_backups.cli as cli_module

    with patch.object(cli_module, "main", return_value=0) as main_mock:
        with pytest.raises(SystemExit) as exc:
            raise SystemExit(cli_module.main())
    assert exc.value.code == 0
    main_mock.assert_called_once_with()
