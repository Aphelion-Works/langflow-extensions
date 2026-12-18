"""Stage a provider build and produce a versioned wheel.

The wheel version includes a hash of the non-secret registry so a changed
provider list is not installed as the same cached version. The previous wheel
in the output directory is moved to ``rollback`` before the new file is written.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess  # nosec B404
import sys
from pathlib import Path

from lfx_custom_providers.manifest import PACKAGE_VERSION, write_generated
from lfx_custom_providers.registry import Registry, RegistryError

_IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "dist",
    "build",
    "*.egg-info",
    "extension.json",
)


def package_root() -> Path:
    """Return the ``lfx-custom-providers`` project directory."""
    return Path(__file__).resolve().parents[2]


def content_hash(registry: Registry) -> str:
    payload = registry.export_document(include_endpoints=True)
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def version_for(registry: Registry) -> str:
    return f"{PACKAGE_VERSION}+r.{content_hash(registry)}"


def build_wheel(
    registry: Registry,
    *,
    source_root: Path | None = None,
    outdir: Path,
) -> Path:
    """Materialize the manifest and build a wheel. An empty registry is refused."""
    if not registry.providers:
        raise RegistryError(
            "No providers are configured. Create one before building. "
            "An empty manifest is not a valid Langflow extension and is not installed."
        )
    root = source_root or package_root()
    outdir.mkdir(parents=True, exist_ok=True)
    stage = outdir / ".stage"
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(root, stage, ignore=_IGNORE)
    package_dir = stage / "src" / "lfx_custom_providers"
    version = version_for(registry)
    write_generated(package_dir, registry.providers, version=version)
    _rewrite_version(stage / "pyproject.toml", version)
    _preserve_previous_wheel(outdir)
    completed = subprocess.run(  # nosec B603
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--no-isolation",
            "--outdir",
            str(outdir),
        ],
        cwd=stage,
        check=False,
        capture_output=True,
        text=True,
    )
    shutil.rmtree(stage, ignore_errors=True)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise RegistryError(f"Wheel build failed. {detail}")
    wheels = sorted(outdir.glob("lfx_custom_providers-*.whl"))
    if not wheels:
        raise RegistryError("Wheel build finished without a wheel.")
    return wheels[-1]


def install_command(python: Path, wheel: Path) -> list[str]:
    return [
        str(python),
        "-m",
        "pip",
        "install",
        "--force-reinstall",
        "--no-deps",
        str(wheel),
    ]


def desktop_python() -> Path:
    return Path.home() / ".langflow" / ".langflow-venv" / "bin" / "python"


def _rewrite_version(pyproject: Path, version: str) -> None:
    text = pyproject.read_text(encoding="utf-8")
    needle = f'version = "{PACKAGE_VERSION}"'
    if needle not in text:
        raise RegistryError("Could not find the package version to stamp.")
    pyproject.write_text(
        text.replace(needle, f'version = "{version}"', 1), encoding="utf-8"
    )


def _preserve_previous_wheel(outdir: Path) -> None:
    existing = sorted(
        path for path in outdir.glob("lfx_custom_providers-*.whl") if path.is_file()
    )
    if not existing:
        return
    rollback = outdir / "rollback"
    rollback.mkdir(exist_ok=True)
    previous = existing[-1]
    target = rollback / previous.name
    if target.exists():
        target.unlink()
    shutil.move(str(previous), target)
