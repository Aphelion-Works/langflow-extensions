"""ManagerService branches not covered by the happy-path CRUD test."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from lfx_custom_providers.manager_service import (
    ManagerService,
    _validate_wheel_light,
    _wheel_version,
    error_dict,
)
from lfx_custom_providers.registry import RegistryError

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def _service(tmp_path: Path) -> ManagerService:
    return ManagerService(
        registry_path=tmp_path / "registry.json",
        state_path=tmp_path / "state.json",
        outdir=tmp_path / "dist",
        source_root=PACKAGE_ROOT,
    )


def test_service_error_results(tmp_path: Path) -> None:
    service = _service(tmp_path)
    result = service.rename_provider("missing", "x")
    assert not result["ok"]
    payload = error_dict(RegistryError("boom", code=7))
    assert payload["code"] == 7


def test_export_import_paths(tmp_path: Path) -> None:
    service = _service(tmp_path)
    service.add_provider("One")
    path = tmp_path / "export.json"
    exported = service.export_json(path, include_endpoints=True)
    assert exported["path"] == str(path)
    fresh = ManagerService(registry_path=tmp_path / "other.json")
    imported = fresh.import_json(path=path)
    assert imported["imported_count"] == 1


def test_import_requires_document(tmp_path: Path) -> None:
    service = _service(tmp_path)
    bad = service.import_json(document=None, path=None)
    assert not bad["ok"]
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    unreadable = service.import_json(path=broken)
    assert not unreadable["ok"]


def test_save_to_desktop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _service(tmp_path)
    empty = service.save_to_desktop()
    assert not empty["ok"]
    service.add_provider("One")
    interpreter = tmp_path / "python"
    interpreter.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    interpreter.chmod(0o755)
    from wsgi_helpers import mock_pip_install_only

    mock_pip_install_only(monkeypatch)
    saved = service.save_to_desktop(python=interpreter)
    assert saved["ok"]
    assert saved["version"]
    assert service.pending_restart()["pending"] is False


def test_install_wheel_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _service(tmp_path)
    service.add_provider("One")
    built = service.apply_build()
    wheel = Path(built["wheel"])
    missing = service.install_wheel(tmp_path / "missing.whl")
    assert not missing["ok"]
    no_interpreter = service.install_wheel(
        wheel, python=tmp_path / "missing-python", dry_run=True
    )
    assert no_interpreter["ok"]

    interpreter = tmp_path / "python"
    interpreter.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    interpreter.chmod(0o755)
    completed = MagicMock(returncode=0)
    monkeypatch.setattr(
        "lfx_custom_providers.manager_service.subprocess.run",
        lambda *a, **k: completed,
    )
    installed = service.install_wheel(wheel, python=interpreter)
    assert installed["ok"]
    restart = service.pending_restart()
    assert restart["pending"] is False


def test_state_and_empty_pending(tmp_path: Path) -> None:
    service = _service(tmp_path)
    empty = service.pending_restart()
    assert empty["reason"] == "no_providers"
    service.state_path.write_text("[]", encoding="utf-8")
    with pytest.raises(RegistryError):
        service._load_state()


def test_diagnostics_and_wheel_helpers(tmp_path: Path) -> None:
    service = _service(tmp_path)
    service.add_provider("One")
    built = service.apply_build()
    wheel = Path(built["wheel"])
    diag = service.diagnostics(validate_wheel=wheel)
    assert diag["ok"]
    assert "extension_validation" in diag
    assert _wheel_version(Path("lfx_custom_providers-1.2.3+build.whl")) == "1.2.3+build"
    assert _wheel_version(Path("other.whl")) is None
    assert _validate_wheel_light(tmp_path / "missing.whl")["ok"] is False


def test_service_export_oserror(tmp_path: Path) -> None:
    service = _service(tmp_path)
    service.add_provider("One")
    blocker = tmp_path / "blocked"
    blocker.mkdir()
    result = service.export_json(blocker)
    assert not result["ok"]


def test_install_subprocess_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service(tmp_path)
    service.add_provider("One")
    wheel = Path(service.apply_build()["wheel"])
    interpreter = tmp_path / "python"
    interpreter.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    interpreter.chmod(0o755)
    completed = MagicMock(returncode=3)
    monkeypatch.setattr(
        "lfx_custom_providers.manager_service.subprocess.run",
        lambda *a, **k: completed,
    )
    result = service.install_wheel(wheel, python=interpreter)
    assert not result["ok"]
