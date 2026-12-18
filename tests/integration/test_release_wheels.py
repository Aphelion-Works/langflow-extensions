"""Milestone 4 release wheel build and inspection."""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_release_build_produces_checksums(tmp_path: Path) -> None:
    outdir = tmp_path / "release"
    completed = subprocess.run(  # nosec B603
        [
            sys.executable,
            str(REPO / "scripts" / "release_build.py"),
            "--outdir",
            str(outdir),
        ],
        cwd=REPO,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr or completed.stdout
    manifest = json.loads((outdir / "manifest.json").read_text(encoding="utf-8"))
    sums = (outdir / "SHA256SUMS").read_text(encoding="utf-8")
    for name in manifest["wheels"]:
        assert name in sums
        _inspect_wheel(outdir / name)


def _inspect_wheel(path: Path) -> None:
    assert path.is_file()
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert any(name.endswith("extension.json") for name in names)
        entry = next(name for name in names if name.endswith("entry_points.txt"))
        text = archive.read(entry).decode("utf-8")
        assert "langflow.extensions" in text