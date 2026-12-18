"""CLI create, rename, export, import, and wheel build."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from lfx_custom_providers.cli import main
from lfx_custom_providers.packaging import install_command

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def test_cli_round_trip_and_wheel(tmp_path: Path) -> None:
    config = tmp_path / "registry.json"
    exported = tmp_path / "export.json"
    assert (
        main(
            [
                "--config",
                str(config),
                "add",
                "--name",
                "Gateway",
                "--base-url",
                "http://127.0.0.1:8000/v1",
            ]
        )
        == 0
    )
    assert main(["--config", str(config), "add", "--name", "Remote"]) == 0
    document = json.loads(config.read_text(encoding="utf-8"))
    provider_id = document["providers"][0]["id"]
    assert (
        main(["--config", str(config), "rename", provider_id, "--name", "Gateway Prod"])
        == 0
    )
    assert main(["--config", str(config), "remove", provider_id]) == 2
    assert len(json.loads(config.read_text(encoding="utf-8"))["providers"]) == 2
    assert main(["--config", str(config), "export", str(exported)]) == 0
    exported_doc = json.loads(exported.read_text(encoding="utf-8"))
    assert "base_url" not in exported_doc["providers"][0]
    assert '"api_key"' not in exported.read_text(encoding="utf-8")
    other = tmp_path / "other.json"
    assert main(["--config", str(other), "import", str(exported)]) == 0
    restored = json.loads(other.read_text(encoding="utf-8"))
    assert restored["providers"][0]["id"] == provider_id
    assert restored["providers"][0]["display_name"] == "Gateway Prod"
    outdir = tmp_path / "dist"
    assert (
        main(
            [
                "--config",
                str(config),
                "build",
                "--source",
                str(PACKAGE_ROOT),
                "--outdir",
                str(outdir),
            ]
        )
        == 0
    )
    wheels = list(outdir.glob("lfx_custom_providers-*.whl"))
    assert len(wheels) == 1
    with zipfile.ZipFile(wheels[0]) as archive:
        names = archive.namelist()
    assert any(name.endswith("extension.json") for name in names)
    assert any(name.endswith("generated/hooks.py") for name in names)
    assert any(name.endswith("generated/registry.json") for name in names)
    command = install_command(Path("/tmp/desktop-python"), wheels[0])
    assert "--force-reinstall" in command
    assert "--no-deps" in command
