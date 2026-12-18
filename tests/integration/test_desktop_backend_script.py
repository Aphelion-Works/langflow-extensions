"""Smoke test for the read-only Desktop backend checker."""

from __future__ import annotations

import subprocess  # nosec B404
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "check_desktop_backend.py"


def test_check_desktop_backend_script_runs() -> None:
    completed = subprocess.run(  # nosec B603
        [sys.executable, str(SCRIPT), "--api-base", "http://127.0.0.1:7860"],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        assert "Could not read" in (completed.stderr or completed.stdout)
    else:
        assert "desktop_backend_ok" in completed.stdout
