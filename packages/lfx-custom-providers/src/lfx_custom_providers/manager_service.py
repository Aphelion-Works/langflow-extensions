"""Thin service for the Milestone 3 visual manager.

Delegates registry persistence and wheel packaging to :mod:`registry` and
:mod:`packaging`. It does not duplicate runtime discovery or validation logic.
"""

from __future__ import annotations

import json
import subprocess  # nosec B404
import zipfile
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version
from pathlib import Path
from typing import Any

from lfx_custom_providers.packaging import (
    build_wheel,
    content_hash,
    desktop_python,
    install_command,
    version_for,
)
from lfx_custom_providers.registry import Provider, Registry, RegistryError

TARGET_LFX_VERSION = "1.14.1"
_DIST_PACKAGE = "lfx-custom-providers"


def default_registry_path() -> Path:
    return Path.home() / ".langflow" / "custom-providers" / "registry.json"


def default_state_path() -> Path:
    return default_registry_path().parent / "manager-state.json"


class ManagerService:
    """Registry and packaging operations for a local visual manager."""

    def __init__(
        self,
        registry_path: Path | None = None,
        *,
        state_path: Path | None = None,
        outdir: Path | None = None,
        source_root: Path | None = None,
    ) -> None:
        self.registry_path = registry_path or default_registry_path()
        self.state_path = state_path or default_state_path()
        self.outdir = outdir or self.registry_path.parent / "dist"
        self.source_root = source_root

    def list_providers(self, *, include_endpoints: bool = True) -> dict[str, Any]:
        registry = self._load_registry()
        return {
            "ok": True,
            "providers": [
                item.public_dict(include_endpoints=include_endpoints)
                for item in registry.providers
            ],
        }

    def add_provider(
        self,
        display_name: str,
        *,
        base_url: str | None = None,
        auth_header_name: str | None = None,
        protocol: str | None = None,
    ) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            provider = registry.add(
                display_name,
                base_url=base_url,
                auth_header_name=auth_header_name,
                protocol=protocol,
            )
            registry.save()
            return _provider_result(provider)
        except RegistryError as exc:
            return error_dict(exc)

    def rename_provider(self, provider_id: str, display_name: str) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            provider = registry.rename(provider_id, display_name)
            registry.save()
            return _provider_result(provider)
        except RegistryError as exc:
            return error_dict(exc)

    def remove_provider(self, provider_id: str) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            provider = registry.remove(provider_id)
            registry.save()
            return {
                "ok": True,
                "removed": provider.public_dict(include_endpoints=True),
            }
        except RegistryError as exc:
            return error_dict(exc)

    def update_base_url(self, provider_id: str, base_url: str | None) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            provider = registry.update_base_url(provider_id, base_url)
            registry.save()
            return _provider_result(provider)
        except RegistryError as exc:
            return error_dict(exc)

    def update_protocol(self, provider_id: str, protocol: str | None) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            provider = registry.update_protocol(provider_id, protocol)
            registry.save()
            return _provider_result(provider)
        except RegistryError as exc:
            return error_dict(exc)

    def update_auth_header(
        self, provider_id: str, auth_header_name: str | None
    ) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            provider = registry.update_auth_header(provider_id, auth_header_name)
            registry.save()
            return _provider_result(provider)
        except RegistryError as exc:
            return error_dict(exc)

    def export_json(
        self,
        path: Path | None = None,
        *,
        include_endpoints: bool = False,
    ) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            document = registry.export_document(include_endpoints=include_endpoints)
            if path is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    json.dumps(document, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
            payload: dict[str, Any] = {"ok": True, "document": document}
            if path is not None:
                payload["path"] = str(path)
            return payload
        except (RegistryError, OSError) as exc:
            if isinstance(exc, RegistryError):
                return error_dict(exc)
            return error_dict(RegistryError(str(exc)))

    def import_json(
        self,
        document: object | None = None,
        *,
        path: Path | None = None,
    ) -> dict[str, Any]:
        try:
            payload = document
            if payload is None:
                if path is None:
                    raise RegistryError("Import requires a document or a file path.")
                payload = json.loads(path.read_text(encoding="utf-8"))
            registry = self._load_registry()
            added = registry.import_document(payload)
            registry.save()
            return {
                "ok": True,
                "imported_count": len(added),
                "providers": [
                    item.public_dict(include_endpoints=True) for item in added
                ],
            }
        except (RegistryError, OSError, json.JSONDecodeError) as exc:
            if isinstance(exc, RegistryError):
                return error_dict(exc)
            return error_dict(RegistryError(f"Could not read import data: {exc}"))

    def build_preview(self) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            return {
                "ok": True,
                "version": version_for(registry),
                "content_hash": content_hash(registry),
                "provider_count": len(registry.providers),
                "canonical_names": [item.canonical_name for item in registry.providers],
            }
        except RegistryError as exc:
            return error_dict(exc)

    def apply_build(self) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            wheel = build_wheel(
                registry, source_root=self.source_root, outdir=self.outdir
            )
            return {
                "ok": True,
                "wheel": str(wheel),
                "version": version_for(registry),
            }
        except RegistryError as exc:
            return error_dict(exc)
        except OSError as exc:
            return error_dict(RegistryError(str(exc)))

    def save_to_desktop(self, *, python: Path | None = None) -> dict[str, Any]:
        """Build the registry wheel and install it into the Desktop venv."""
        try:
            registry = self._load_registry()
            if not registry.providers:
                raise RegistryError("Add a provider before saving.")
            registry.save()
            built = self.apply_build()
            if not built.get("ok"):
                return built
            wheel = Path(built["wheel"])
            installed = self.install_wheel(wheel, python=python)
            if not installed.get("ok"):
                return installed
            return {
                "ok": True,
                "wheel": installed["wheel"],
                "version": built["version"],
                "installed_version": installed.get("installed_version"),
                "message": installed["message"],
            }
        except RegistryError as exc:
            return error_dict(exc)

    def install_wheel(
        self, wheel: Path, *, dry_run: bool = False, python: Path | None = None
    ) -> dict[str, Any]:
        try:
            interpreter = python or desktop_python()
            if not wheel.is_file():
                raise RegistryError(f"Wheel was not found at {wheel}.")
            if not dry_run and not interpreter.is_file():
                raise RegistryError(f"Desktop Python was not found at {interpreter}.")
            command = install_command(interpreter, wheel)
            if dry_run:
                return {
                    "ok": True,
                    "dry_run": True,
                    "command": command,
                    "message": ("Dry run: Langflow was not changed and was not quit."),
                }
            completed = subprocess.run(command, check=False)  # nosec B603
            if completed.returncode != 0:
                raise RegistryError(
                    f"pip install exited with status {completed.returncode}."
                )
            installed_version = _wheel_version(wheel)
            self._record_install(installed_version)
            return {
                "ok": True,
                "installed_version": installed_version,
                "wheel": str(wheel),
                "message": (
                    "Installed. Restart Langflow Desktop to load the providers. "
                    "This step does not quit the app."
                ),
            }
        except RegistryError as exc:
            return error_dict(exc)

    def pending_restart(self) -> dict[str, Any]:
        try:
            registry = self._load_registry()
            state = self._load_state()
            last_installed = state.get("last_installed_version")
            if not registry.providers:
                return {
                    "ok": True,
                    "pending": False,
                    "reason": "no_providers",
                    "current_version": None,
                    "last_installed_version": last_installed,
                }
            current = version_for(registry)
            pending = last_installed != current
            return {
                "ok": True,
                "pending": pending,
                "current_version": current,
                "last_installed_version": last_installed,
            }
        except RegistryError as exc:
            return error_dict(exc)

    def diagnostics(
        self,
        *,
        validate_wheel: Path | None = None,
    ) -> dict[str, Any]:
        python = desktop_python()
        installed_pkg = _optional_pkg_version(_DIST_PACKAGE)
        installed_lfx = _optional_pkg_version("lfx")
        result: dict[str, Any] = {
            "ok": True,
            "target_lfx_version": TARGET_LFX_VERSION,
            "desktop_python": str(python),
            "desktop_python_exists": python.is_file(),
            "installed_package_version": installed_pkg,
            "installed_lfx_version": installed_lfx,
        }
        if validate_wheel is not None:
            result["extension_validation"] = _validate_wheel_light(validate_wheel)
        restart = self.pending_restart()
        if restart.get("ok"):
            result["pending_restart"] = restart
        return result

    def _load_registry(self) -> Registry:
        return Registry.load(self.registry_path)

    def _load_state(self) -> dict[str, Any]:
        if not self.state_path.exists():
            return {}
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RegistryError(f"Could not read manager state: {exc}") from exc
        if not isinstance(raw, dict):
            raise RegistryError("Manager state must be a JSON object.")
        return raw

    def _save_state(self, state: dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(state, indent=2, sort_keys=True) + "\n"
        temporary = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(self.state_path)

    def _record_install(self, installed_version: str | None) -> None:
        state = self._load_state()
        if installed_version:
            state["last_installed_version"] = installed_version
        self._save_state(state)


def error_dict(exc: RegistryError) -> dict[str, Any]:
    return {"ok": False, "error": str(exc), "code": exc.code}


def _provider_result(provider: Provider) -> dict[str, Any]:
    return {
        "ok": True,
        "provider": provider.public_dict(include_endpoints=True),
    }


def _optional_pkg_version(distribution: str) -> str | None:
    try:
        return pkg_version(distribution)
    except PackageNotFoundError:
        return None


def _wheel_version(wheel: Path) -> str | None:
    stem = wheel.name.removesuffix(".whl")
    prefix = "lfx_custom_providers-"
    if not stem.startswith(prefix):
        return None
    body = stem[len(prefix) :]
    for index, character in enumerate(body):
        if character == "-" and index > 0:
            return body[:index]
    return body or None


def _validate_wheel_light(wheel: Path) -> dict[str, Any]:
    if not wheel.is_file():
        return {"ok": False, "error": f"Wheel was not found at {wheel}."}
    try:
        from lfx.extension.validate import validate_extension
    except ImportError as exc:
        return {"ok": False, "error": f"lfx validation is unavailable: {exc}"}
    try:
        with zipfile.ZipFile(wheel) as archive:
            package_prefix = None
            for name in archive.namelist():
                if name.endswith("extension.json"):
                    package_prefix = name[: -len("extension.json")]
                    break
            if package_prefix is None:
                return {"ok": False, "error": "Wheel does not contain extension.json."}
            members = [
                name
                for name in archive.namelist()
                if name.startswith(package_prefix) and not name.endswith("/")
            ]
        import tempfile

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with zipfile.ZipFile(wheel) as archive:
                for member in members:
                    target = root / member
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(member))
            package_dir = root / package_prefix.rstrip("/")
            report = validate_extension(package_dir)
            error_rows = (
                report.errors.errors
                if hasattr(report.errors, "errors")
                else report.errors
            )
            return {
                "ok": report.ok,
                "errors": [error.message for error in error_rows],
            }
    except (OSError, zipfile.BadZipFile) as exc:
        return {"ok": False, "error": str(exc)}
