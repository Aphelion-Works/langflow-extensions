"""Loopback manager UI smoke tests."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from lfx_custom_providers.manager_service import ManagerService
from lfx_custom_providers.manager_web import create_app


def _start_response(status: str, headers: list[tuple[str, str]], storage: dict) -> None:
    storage["status"] = status
    storage["headers"] = headers


def test_list_and_add_provider(tmp_path: Path) -> None:
    service = ManagerService(
        registry_path=tmp_path / "registry.json", outdir=tmp_path / "dist"
    )
    app = create_app(service)
    storage: dict = {}
    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/",
        "HTTP_HOST": "127.0.0.1:8765",
        "wsgi.input": BytesIO(b""),
        "CONTENT_LENGTH": "0",
    }
    body = b"".join(app(environ, lambda s, h: _start_response(s, h, storage)))
    assert storage["status"].startswith("200")
    assert b"No custom providers" in body

    get_add = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/add",
        "HTTP_HOST": "127.0.0.1",
        "wsgi.input": BytesIO(b""),
        "CONTENT_LENGTH": "0",
    }
    page = b"".join(app(get_add, lambda s, h: _start_response(s, h, storage)))
    assert b"csrf_token" in page

    token = _extract_token(page)
    post_body = (
        f"csrf_token={token}&display_name=Visual+Endpoint"
        "&base_url=http%3A%2F%2F127.0.0.1%3A8000"
    ).encode()
    post_add = {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": "/add",
        "HTTP_HOST": "127.0.0.1",
        "CONTENT_TYPE": "application/x-www-form-urlencoded",
        "CONTENT_LENGTH": str(len(post_body)),
        "wsgi.input": BytesIO(post_body),
        "HTTP_COOKIE": _session_cookie(storage),
    }
    result = b"".join(app(post_add, lambda s, h: _start_response(s, h, storage)))
    assert b"Created" in result
    listing = service.list_providers()
    assert listing["providers"][0]["display_name"] == "Visual Endpoint"


def _extract_token(page: bytes) -> str:
    text = page.decode()
    marker = "name='csrf_token' value='"
    start = text.index(marker) + len(marker)
    end = text.index("'", start)
    return text[start:end]


def _session_cookie(storage: dict) -> str:
    for key, value in storage.get("headers", []):
        if key == "Set-Cookie" and value.startswith("lf_mgr_sid="):
            return value.split(";", 1)[0]
    return ""
