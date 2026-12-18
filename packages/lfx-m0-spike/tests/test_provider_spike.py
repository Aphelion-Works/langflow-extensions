"""Milestone 0 checks against the installed lfx 1.13.5 test environment."""

from __future__ import annotations

import importlib.metadata
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from lfx.base.models.model_metadata import MODEL_PROVIDER_METADATA
from lfx.base.models.provider_registry import clear, provider_id_for
from lfx.extension.loader import load_extension
from lfx.extension.validate import validate_extension

PACKAGE_DIR = Path(__file__).resolve().parents[1]
MANIFEST_DIR = PACKAGE_DIR / "src" / "lfx_m0_spike"
WHEEL_DIR = PACKAGE_DIR / "dist"
WHEEL_NAME = "lfx_m0_spike-0.1.0-py3-none-any.whl"

CANONICAL_NAME = "M0 Compat Spike"
PROVIDER_ID = "local.m0.spike"
DISPLAY_NAME = "M0 Display Label"
RENAMED_DISPLAY_NAME = "M0 Renamed Label"


@pytest.fixture(autouse=True)
def _clear_provider_registry():
    clear()
    yield
    clear()


def test_target_versions() -> None:
    assert sys.version_info[:2] == (3, 13)
    assert importlib.metadata.version("lfx") == "1.13.5"
    assert importlib.metadata.version("langflow") == "1.13.5"
    assert importlib.metadata.version("langflow-base") == "1.13.5"
    assert importlib.metadata.version("langchain-openai") == "1.4.1"


def test_manifest_sets_provider_id_and_display_name() -> None:
    report = validate_extension(MANIFEST_DIR)
    assert report.ok, [error.message for error in report.errors.errors]
    assert report.manifest is not None
    assert report.manifest.bundles == []
    assert len(report.manifest.providers) == 1
    provider = report.manifest.providers[0]
    assert provider.name == CANONICAL_NAME
    assert provider.provider_id == PROVIDER_ID
    assert provider.display_name == DISPLAY_NAME
    assert provider.live is True
    assert provider.display_name != provider.name
    assert provider.provider_id != provider.name
    assert provider.name != "OpenAI Compatible"


def test_cli_validate() -> None:
    lfx_bin = Path(sys.executable).with_name("lfx")
    completed = subprocess.run(
        [str(lfx_bin), "extension", "validate", str(MANIFEST_DIR), "--format", "json"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    provider = payload["manifest"]["providers"][0]
    assert provider["provider_id"] == PROVIDER_ID
    assert provider["display_name"] == DISPLAY_NAME


def test_load_keeps_canonical_identity_apart_from_display_name() -> None:
    result = load_extension(MANIFEST_DIR)
    assert result.ok, [error.message for error in result.errors]
    assert result.warnings == []
    assert result.bundle is None

    metadata = MODEL_PROVIDER_METADATA[CANONICAL_NAME]
    assert metadata["provider_id"] == PROVIDER_ID
    assert metadata["display_name"] == DISPLAY_NAME
    assert metadata["display_name"] != CANONICAL_NAME
    assert provider_id_for(CANONICAL_NAME) == PROVIDER_ID
    assert provider_id_for(DISPLAY_NAME) == PROVIDER_ID
    assert provider_id_for(PROVIDER_ID) == PROVIDER_ID


def test_display_name_change_keeps_provider_id_and_canonical_name(
    tmp_path: Path,
) -> None:
    shutil.copytree(MANIFEST_DIR, tmp_path / "lfx_m0_spike")
    manifest_path = tmp_path / "lfx_m0_spike" / "extension.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["providers"][0]["display_name"] = RENAMED_DISPLAY_NAME
    assert manifest["providers"][0]["name"] == CANONICAL_NAME
    assert manifest["providers"][0]["provider_id"] == PROVIDER_ID
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    result = load_extension(tmp_path / "lfx_m0_spike")
    assert result.ok, [error.message for error in result.errors]
    assert result.warnings == []

    metadata = MODEL_PROVIDER_METADATA[CANONICAL_NAME]
    assert metadata["provider_id"] == PROVIDER_ID
    assert metadata["display_name"] == RENAMED_DISPLAY_NAME
    assert provider_id_for(CANONICAL_NAME) == PROVIDER_ID
    assert provider_id_for(PROVIDER_ID) == PROVIDER_ID
    assert provider_id_for(RENAMED_DISPLAY_NAME) == PROVIDER_ID
    assert provider_id_for(DISPLAY_NAME) is None


def test_committed_wheel_entry_point(tmp_path: Path) -> None:
    wheel = WHEEL_DIR / WHEEL_NAME
    assert wheel.is_file(), f"missing {wheel}"
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
    assert "lfx_m0_spike/extension.json" in names
    assert any(name.endswith("entry_points.txt") for name in names)

    script = tmp_path / "_entry_point_check.py"
    script.write_text(
        "\n".join(
            [
                "import importlib.metadata as metadata",
                "from lfx.extension.discovery import discover_installed_extensions",
                "eps = [ep for ep in metadata.entry_points(group='langflow.extensions') if ep.name == 'lfx-m0-spike']",
                "assert len(eps) == 1, eps",
                "assert eps[0].value == 'lfx_m0_spike'",
                "found = [item for item in discover_installed_extensions()[0] if item.extension_id == 'lfx-m0-spike']",
                "assert len(found) == 1, found",
                "assert found[0].bundle_name is None",
                "provider = found[0].manifest.manifest.providers[0]",
                "assert provider.name == 'M0 Compat Spike'",
                "assert provider.provider_id == 'local.m0.spike'",
                "assert provider.display_name == 'M0 Display Label'",
                "assert provider.live is True",
                "assert provider.name != 'OpenAI Compatible'",
            ]
        ),
        encoding="utf-8",
    )
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--force-reinstall",
                "--no-deps",
                str(wheel),
            ],
            check=True,
        )
        subprocess.run([sys.executable, str(script)], check=True)
    finally:
        subprocess.run(
            [sys.executable, "-m", "pip", "uninstall", "-y", "lfx-m0-spike"],
            check=False,
        )
