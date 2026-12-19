"""Cover the loopback manager WSGI routes and guards."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from lfx_custom_providers.manager_service import ManagerService
from lfx_custom_providers.manager_web import create_app, serve
from wsgi_helpers import (
    establish_session,
    mock_pip_install_only,
    post_form,
    wsgi_request,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def _service(tmp_path: Path) -> ManagerService:
    return ManagerService(
        registry_path=tmp_path / "registry.json",
        state_path=tmp_path / "state.json",
        outdir=tmp_path / "dist",
        source_root=PACKAGE_ROOT,
    )


def test_forbidden_host_and_csrf(tmp_path: Path) -> None:
    app = create_app(_service(tmp_path))
    storage, body = wsgi_request(app, host="evil.example")
    assert storage["status"].startswith("403")
    assert b"loopback" in body

    storage, _ = wsgi_request(app, method="POST", path="/add", body=b"x=1")
    assert storage["status"].startswith("403")


def test_home_lists_providers_and_pending_banner(tmp_path: Path) -> None:
    service = _service(tmp_path)
    service.add_provider("Alpha", base_url="http://127.0.0.1:8000")
    app = create_app(service)
    storage, body = wsgi_request(app)
    assert storage["status"].startswith("200")
    assert b"Alpha" in body
    assert b"warn" in body


def test_edit_remove_import_save_diagnostics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service(tmp_path)
    added = service.add_provider("Alpha", base_url="http://127.0.0.1:8000")
    provider_id = added["provider"]["id"]
    app = create_app(service)
    cookie, token = establish_session(app, "/add")

    storage, page = wsgi_request(app, path=f"/edit/{provider_id}", cookie=cookie)
    assert b"Alpha" in page
    storage, page = post_form(
        app,
        f"/edit/{provider_id}",
        {"display_name": "Beta", "base_url": "http://127.0.0.1:9000"},
        cookie=cookie,
        token=token,
    )
    assert b"Saved" in page

    cookie, token = establish_session(app, "/add")
    storage, page = wsgi_request(app, path=f"/remove/{provider_id}", cookie=cookie)
    assert b"Remove" in page
    storage, page = post_form(
        app,
        f"/remove/{provider_id}",
        {"confirm": "yes"},
        cookie=cookie,
        token=token,
    )
    assert b"Removed" in page

    imported_doc = {
        "schema_version": 1,
        "providers": [added["provider"]],
    }
    cookie, token = establish_session(app, "/import")
    body = b"".join(
        [
            b"--abc123\r\n",
            f'Content-Disposition: form-data; name="csrf_token"\r\n\r\n{token}\r\n'.encode(),
            b"--abc123\r\n",
            b'Content-Disposition: form-data; name="confirm"\r\n\r\nyes\r\n',
            b"--abc123\r\n",
            b'Content-Disposition: form-data; name="file"; filename="providers.json"\r\n',
            b"Content-Type: application/json\r\n\r\n",
            json.dumps(imported_doc).encode(),
            b"\r\n--abc123--\r\n",
        ]
    )
    storage, page = wsgi_request(
        app,
        method="POST",
        path="/import",
        body=body,
        content_type="multipart/form-data; boundary=abc123",
        cookie=cookie,
    )
    assert b"Imported" in page

    cookie, token = establish_session(app, "/save")
    storage, page = wsgi_request(app, path="/save", cookie=cookie)
    assert b"Save" in page
    mock_pip_install_only(monkeypatch)
    interpreter = tmp_path / "python"
    interpreter.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    interpreter.chmod(0o755)
    monkeypatch.setattr(
        "lfx_custom_providers.manager_service.desktop_python",
        lambda: interpreter,
    )
    storage, page = post_form(
        app, "/save", {"confirm": "yes"}, cookie=cookie, token=token
    )
    assert b"Saved" in page

    storage, page = wsgi_request(app, path="/diagnostics", cookie=cookie)
    assert b"Diagnostics" in page

    storage, payload = wsgi_request(
        app, path="/export/download", query="include_endpoints=1", cookie=cookie
    )
    assert storage["status"].startswith("200")
    exported = json.loads(payload.decode())
    assert exported["providers"]


def test_manager_web_error_paths(tmp_path: Path) -> None:
    service = _service(tmp_path)
    service.add_provider("Only")
    app = create_app(service)
    cookie, token = establish_session(app, "/save")
    storage, page = post_form(
        app, "/save", {"confirm": "no"}, cookie=cookie, token=token
    )
    assert storage["status"].startswith("400")

    service.remove_provider(service.list_providers()["providers"][0]["id"])
    cookie, token = establish_session(app, "/import")
    body = b"".join(
        [
            b"--emptyimp\r\n",
            f'Content-Disposition: form-data; name="csrf_token"\r\n\r\n{token}\r\n'.encode(),
            b"--emptyimp\r\n",
            b'Content-Disposition: form-data; name="confirm"\r\n\r\nyes\r\n',
            b"--emptyimp--\r\n",
        ]
    )
    storage, page = wsgi_request(
        app,
        method="POST",
        path="/import",
        body=body,
        content_type="multipart/form-data; boundary=emptyimp",
        cookie=cookie,
    )
    assert b"Choose a JSON file" in page

    storage, page = wsgi_request(app, path="/missing")
    assert storage["status"].startswith("404")

    empty = _service(tmp_path / "nested")
    empty_app = create_app(empty)
    storage, page = wsgi_request(empty_app, path="/save")
    assert b"Add a provider before saving" in page


def test_multipart_and_fields_helpers(tmp_path: Path) -> None:
    app = create_app(_service(tmp_path))
    cookie, token = establish_session(app, "/add")
    storage, page = post_form(
        app,
        "/add",
        {"display_name": "From Form", "base_url": "127.0.0.1:8000"},
        cookie=cookie,
        token=token,
    )
    assert b"Created" in page

    storage, _ = wsgi_request(
        app,
        method="POST",
        path="/add",
        body=b"csrf_token=bad&display_name=x",
        content_type="application/x-www-form-urlencoded",
        cookie=cookie,
    )
    assert storage["status"].startswith("403")


def test_serve_rejects_non_loopback() -> None:
    with pytest.raises(SystemExit):
        serve(host="0.0.0.0")


def test_serve_stops_cleanly_on_keyboard_interrupt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _FakeHttpd:
        def serve_forever(self) -> None:
            raise KeyboardInterrupt()

        def __enter__(self) -> _FakeHttpd:
            return self

        def __exit__(self, *args: object) -> bool:
            return False

    monkeypatch.setattr(
        "lfx_custom_providers.manager_web.make_server",
        lambda *args, **kwargs: _FakeHttpd(),
    )
    serve(host="127.0.0.1", port=8765, config=tmp_path / "registry.json")