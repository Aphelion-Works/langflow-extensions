"""CLI commands and failure paths."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from lfx_custom_providers.cli import main


def _seed(path: Path) -> None:
    assert (
        main(
            [
                "--config",
                str(path),
                "add",
                "--name",
                "Alpha",
                "--base-url",
                "127.0.0.1:8000",
            ]
        )
        == 0
    )


def test_cli_list_export_and_remove_confirm(tmp_path: Path) -> None:
    config = tmp_path / "registry.json"
    assert main(["--config", str(config), "list"]) == 0
    _seed(config)
    assert main(["--config", str(config), "list"]) == 0
    document = __import__("json").loads(config.read_text(encoding="utf-8"))
    provider_id = document["providers"][0]["id"]
    assert main(["--config", str(config), "remove", provider_id]) == 2
    export_path = tmp_path / "out.json"
    assert (
        main(
            [
                "--config",
                str(config),
                "export",
                str(export_path),
                "--include-endpoints",
            ]
        )
        == 0
    )
    assert "base_url" in export_path.read_text(encoding="utf-8")


def test_cli_install_and_registry_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "registry.json"
    _seed(config)
    outdir = tmp_path / "dist"
    assert (
        main(
            [
                "--config",
                str(config),
                "build",
                "--source",
                str(Path(__file__).resolve().parents[1]),
                "--outdir",
                str(outdir),
            ]
        )
        == 0
    )
    wheel = next(outdir.glob("*.whl"))
    assert (
        main(
            [
                "--config",
                str(config),
                "install",
                "--desktop",
                "--wheel",
                str(wheel),
                "--dry-run",
            ]
        )
        == 0
    )
    assert (
        main(["--config", str(config), "import", str(tmp_path / "missing.json")]) != 0
    )

    monkeypatch.setattr(
        "lfx_custom_providers.manager_web.serve",
        lambda **_kwargs: None,
    )
    assert (
        main(
            [
                "--config",
                str(config),
                "serve",
                "--host",
                "127.0.0.1",
                "--port",
                "8766",
            ]
        )
        == 0
    )
    assert main(["--config", str(config), "serve", "--host", "0.0.0.0"]) != 0


def test_cli_install_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "registry.json"
    _seed(config)
    wheel = tmp_path / "pkg.whl"
    wheel.write_bytes(b"zip")
    interpreter = tmp_path / "python"
    interpreter.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        "lfx_custom_providers.cli.desktop_python",
        lambda: interpreter,
    )
    completed = MagicMock(returncode=5)
    monkeypatch.setattr(
        "lfx_custom_providers.cli.subprocess.run", lambda *a, **k: completed
    )
    assert (
        main(
            [
                "--config",
                str(config),
                "install",
                "--desktop",
                "--wheel",
                str(wheel),
            ]
        )
        == 5
    )
