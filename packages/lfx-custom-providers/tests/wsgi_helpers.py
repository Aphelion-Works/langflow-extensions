"""Shared helpers for exercising the loopback manager WSGI app."""

from __future__ import annotations

from io import BytesIO
from typing import Any
from unittest.mock import MagicMock
from urllib.parse import quote

import pytest


def start_response(storage: dict[str, Any]) -> Any:
    def callback(status: str, headers: list[tuple[str, str]]) -> None:
        storage["status"] = status
        storage["headers"] = headers

    return callback


def session_cookie(storage: dict[str, Any]) -> str:
    for key, value in storage.get("headers", []):
        if key == "Set-Cookie" and value.startswith("lf_mgr_sid="):
            return value.split(";", 1)[0]
    return ""


def csrf_token(page: bytes) -> str:
    text = page.decode()
    marker = "name='csrf_token' value='"
    start = text.index(marker) + len(marker)
    end = text.index("'", start)
    return text[start:end]


def wsgi_request(
    app: Any,
    *,
    method: str = "GET",
    path: str = "/",
    host: str = "127.0.0.1",
    body: bytes = b"",
    content_type: str = "",
    cookie: str = "",
    query: str = "",
) -> tuple[dict[str, Any], bytes]:
    storage: dict[str, Any] = {}
    environ: dict[str, Any] = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "HTTP_HOST": host,
        "wsgi.input": BytesIO(body),
        "CONTENT_LENGTH": str(len(body)),
        "QUERY_STRING": query,
    }
    if content_type:
        environ["CONTENT_TYPE"] = content_type
    if cookie:
        environ["HTTP_COOKIE"] = cookie
    payload = b"".join(app(environ, start_response(storage)))
    return storage, payload


def establish_session(app: Any, path: str = "/add") -> tuple[str, str]:
    """Return session cookie header value and a fresh CSRF token from a form page."""
    storage, page = wsgi_request(app, path=path)
    cookie = session_cookie(storage)
    token = csrf_token(page)
    if not token and path != "/add":
        storage, page = wsgi_request(app, path="/add", cookie=cookie)
        token = csrf_token(page)
    return cookie, token


def post_form(
    app: Any,
    path: str,
    fields: dict[str, str],
    *,
    cookie: str,
    token: str,
) -> tuple[dict[str, Any], bytes]:
    body_fields = {**fields, "csrf_token": token}
    body = "&".join(
        f"{quote(key, safe='')}={quote(value, safe='')}"
        for key, value in body_fields.items()
    ).encode()
    return wsgi_request(
        app,
        method="POST",
        path=path,
        body=body,
        content_type="application/x-www-form-urlencoded",
        cookie=cookie,
    )


def mock_pip_install_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let wheel builds run, but skip real pip install."""
    import subprocess

    real_run = subprocess.run

    def selective_run(command: list[str], *args: object, **kwargs: object) -> object:
        if (
            isinstance(command, list)
            and len(command) >= 3
            and command[2] == "install"
        ):
            return MagicMock(returncode=0)
        return real_run(command, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(
        "lfx_custom_providers.manager_service.subprocess.run", selective_run
    )