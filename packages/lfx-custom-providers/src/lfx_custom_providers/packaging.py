"""Stage a provider build and produce a versioned wheel.

The wheel version includes a hash of the non-secret registry so a changed
provider list is not installed as the same cached version. The previous wheel
in the output directory is moved to ``rollback`` before the new file is written.
"""

from __future__ import annotations

import base64
import hashlib
import json
import shutil
import subprocess  # nosec B404
import sys
import zipfile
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
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        if (candidate / "pyproject.toml").is_file() and (
            candidate / "src" / "lfx_custom_providers"
        ).is_dir():
            return candidate
    return here.parents[2]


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
    try:
        wheel = _build_staged_wheel(stage, outdir, version)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return wheel


def _build_staged_wheel(stage: Path, outdir: Path, version: str) -> Path:
    """Build a wheel from a staged project tree without ``python -m build``."""
    hatchling_error = "hatchling is not available"
    try:
        return _build_staged_wheel_hatchling(stage, outdir)
    except OSError as exc:
        hatchling_error = str(exc)

    try:
        return assemble_wheel_from_stage(stage, outdir, version)
    except OSError as exc:
        raise RegistryError(
            f"Wheel build failed ({hatchling_error}). Fallback assembly also failed: {exc}"
        ) from exc


def _build_staged_wheel_hatchling(stage: Path, outdir: Path) -> Path:
    import importlib.util

    if importlib.util.find_spec("hatchling") is None:
        raise OSError("hatchling is not installed")
    completed = subprocess.run(  # nosec B603
        [
            sys.executable,
            "-m",
            "hatchling",
            "build",
            "--target",
            "wheel",
            "-d",
            str(outdir),
        ],
        cwd=stage,
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise OSError(detail or f"hatchling exited with status {completed.returncode}")
    wheels = sorted(outdir.glob("lfx_custom_providers-*.whl"))
    if not wheels:
        raise OSError("hatchling build finished without a wheel.")
    return wheels[-1]


def _record_hash(data: bytes) -> str:
    digest = hashlib.sha256(data).digest()
    return "sha256=" + base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def assemble_wheel_from_stage(stage: Path, outdir: Path, version: str) -> Path:
    """Assemble a pure-Python wheel without the ``build`` package or hatchling."""
    package_src = stage / "src" / "lfx_custom_providers"
    if not package_src.is_dir():
        msg = "Staged lfx_custom_providers package directory is missing."
        raise OSError(msg)

    dist_name = "lfx_custom_providers"
    distribution_label = "lfx-custom-providers"
    dist_info = f"{dist_name}-{version}.dist-info"
    wheel_path = outdir / f"{dist_name}-{version}-py3-none-any.whl"

    file_entries: list[tuple[str, bytes]] = []
    for path in sorted(package_src.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(package_src).as_posix()
        file_entries.append((f"{dist_name}/{relative}", path.read_bytes()))

    metadata = (
        "Metadata-Version: 2.1\n"
        f"Name: {distribution_label}\n"
        f"Version: {version}\n"
        "Requires-Python: >=3.10\n"
    ).encode()
    wheel_metadata = (
        "Wheel-Version: 1.0\n"
        "Generator: lfx-custom-providers\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    ).encode()
    file_entries.append((f"{dist_info}/METADATA", metadata))
    file_entries.append((f"{dist_info}/WHEEL", wheel_metadata))

    record_lines: list[str] = []
    with zipfile.ZipFile(wheel_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for arcname, payload in file_entries:
            archive.writestr(arcname, payload)
            record_lines.append(f"{arcname},{_record_hash(payload)},{len(payload)}")
        record_lines.append(f"{dist_info}/RECORD,,")
        archive.writestr(f"{dist_info}/RECORD", "\n".join(record_lines).encode())

    return wheel_path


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
