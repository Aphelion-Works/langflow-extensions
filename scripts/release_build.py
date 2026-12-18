#!/usr/bin/env python3
"""Build release wheels and write SHA-256 checksums."""

from __future__ import annotations

import hashlib
import json
import subprocess  # nosec B404
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--outdir",
        type=Path,
        default=REPO / "dist" / "release",
        help="Output directory for wheels and SHA256SUMS.",
    )
    args = parser.parse_args(argv)
    outdir = args.outdir
    outdir.mkdir(parents=True, exist_ok=True)
    wheels: list[Path] = []
    wheels.append(_build_m0(outdir))
    sums_path = outdir / "SHA256SUMS"
    lines = []
    for wheel in wheels:
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        lines.append(f"{digest}  {wheel.name}\n")
    sums_path.write_text("".join(lines), encoding="utf-8")
    manifest = {
        "wheels": [wheel.name for wheel in wheels],
        "sha256sums": sums_path.name,
    }
    (outdir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    for wheel in wheels:
        print(wheel)
    print(sums_path)
    return 0


def _build_m0(outdir: Path) -> Path:
    package = REPO / "packages" / "lfx-m0-spike"
    _run(
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--no-isolation",
            "--outdir",
            str(outdir),
        ],
        cwd=package,
    )
    return _latest_wheel(outdir, "lfx_m0_spike-")


def _run(command: list[str], *, cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, check=False)  # nosec B603
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def _latest_wheel(outdir: Path, prefix: str) -> Path:
    wheels = sorted(path for path in outdir.glob(f"{prefix}*.whl") if path.is_file())
    if not wheels:
        raise SystemExit(f"No wheel with prefix {prefix} in {outdir}")
    return wheels[-1]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
