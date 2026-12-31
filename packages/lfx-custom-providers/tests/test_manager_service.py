"""Tests for the Milestone 3 manager service layer."""

from __future__ import annotations

from pathlib import Path

from lfx_custom_providers.manager_service import ManagerService


def test_manager_crud_and_pending_restart(tmp_path: Path) -> None:
    registry = tmp_path / "registry.json"
    state = tmp_path / "manager-state.json"
    outdir = tmp_path / "dist"
    service = ManagerService(registry_path=registry, state_path=state, outdir=outdir)

    added = service.add_provider("Alpha", base_url="http://127.0.0.1:8000")
    assert added["ok"]
    provider_id = added["provider"]["id"]

    renamed = service.rename_provider(provider_id, "Alpha renamed")
    assert renamed["ok"]
    assert renamed["provider"]["display_name"] == "Alpha renamed"

    updated = service.update_base_url(provider_id, "http://127.0.0.1:9000/v1")
    assert updated["ok"]
    assert updated["provider"]["base_url"] == "http://127.0.0.1:9000/v1"

    preview = service.build_preview()
    assert preview["ok"]
    assert preview["provider_count"] == 1

    restart = service.pending_restart()
    assert restart["ok"]
    assert restart["pending"] is True

    built = service.apply_build()
    assert built["ok"]
    wheel = Path(built["wheel"])
    assert wheel.is_file()

    dry = service.install_wheel(wheel, dry_run=True)
    assert dry["ok"]
    assert "--force-reinstall" in dry["command"]

    exported = service.export_json(include_endpoints=False)
    assert "api_key" not in exported["document"]
    assert all("api_key_variable" in row for row in exported["document"]["providers"])

    removed = service.remove_provider(provider_id)
    assert removed["ok"]


def test_default_outdir_is_registry_directory(tmp_path: Path) -> None:
    registry = tmp_path / "registry.json"
    service = ManagerService(registry_path=registry)
    assert service.outdir == tmp_path / "dist"


def test_apply_build_records_oserror(tmp_path: Path) -> None:
    registry = tmp_path / "registry.json"
    blocker = tmp_path / "dist"
    blocker.write_text("not a directory", encoding="utf-8")
    service = ManagerService(registry_path=registry, outdir=blocker)
    service.add_provider("One")
    built = service.apply_build()
    assert not built["ok"]
    assert built["error"]


def test_import_refuses_duplicate_ids(tmp_path: Path) -> None:
    registry = tmp_path / "registry.json"
    service = ManagerService(registry_path=registry)
    service.add_provider("One")
    document = service.export_json(include_endpoints=True)["document"]
    again = service.import_json(document)
    assert not again["ok"]
    assert "already exist" in again["error"]
