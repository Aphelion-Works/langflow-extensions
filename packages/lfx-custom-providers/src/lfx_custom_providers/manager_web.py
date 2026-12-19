"""Loopback-only WSGI UI for the custom provider manager."""

from __future__ import annotations

import html
import io
import json
import re
import secrets
import sys
from http import HTTPStatus
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl
from wsgiref.simple_server import WSGIServer, make_server

from lfx_custom_providers.manager_service import ManagerService, default_registry_path
from lfx_custom_providers.registry import Registry, RegistryError

_MAX_UPLOAD = 256_000
_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]"})


def create_app(service: ManagerService) -> Callable[..., list[bytes]]:
    sessions: dict[str, str] = {}

    def application(
        environ: dict[str, Any], start_response: Callable[..., Any]
    ) -> list[bytes]:
        environ = _cache_request_body(environ)
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/") or "/"
        if not _host_allowed(environ):
            page = _layout(
                "Forbidden", "<p>This manager accepts loopback requests only.</p>"
            )
            return _html(start_response, HTTPStatus.FORBIDDEN, page, environ, sessions)
        if method == "POST" and not _csrf_ok(environ, sessions):
            page = _layout("Forbidden", "<p>The form token was missing or invalid.</p>")
            return _html(start_response, HTTPStatus.FORBIDDEN, page, environ, sessions)
        try:
            if path == "/export/download":
                query = environ.get("QUERY_STRING", "")
                include = "include_endpoints=1" in query
                payload = _ok(service.export_json(include_endpoints=include))[
                    "document"
                ]
                body = json.dumps(payload, indent=2, sort_keys=True) + "\n"
                return _bytes(
                    start_response,
                    HTTPStatus.OK,
                    body.encode("utf-8"),
                    [("Content-Type", "application/json; charset=utf-8")],
                )
            body, status = _route(service, environ, sessions, method, path)
        except RegistryError as exc:
            body = _layout("Error", f"<p class='error'>{html.escape(str(exc))}</p>")
            status = HTTPStatus.BAD_REQUEST
        return _html(start_response, status, body, environ, sessions)

    return application


def serve(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    config: Path | None = None,
) -> None:
    if host not in {"127.0.0.1", "::1"}:
        raise SystemExit("The manager binds to loopback only.")
    service = ManagerService(registry_path=config or default_registry_path())
    app = create_app(service)
    with make_server(host, port, app, WSGIServer) as httpd:
        print(
            f"Custom provider manager on http://{host}:{port}/\n"
            "Loopback only. Restart Langflow Desktop after installing a build.\n"
            "Press Ctrl+C to stop.",
            file=sys.stderr,
        )
        httpd.serve_forever()


def _route(
    service: ManagerService,
    environ: dict[str, Any],
    sessions: dict[str, str],
    method: str,
    path: str,
) -> tuple[str, HTTPStatus]:
    token = _csrf_token(environ, sessions)
    nav = _nav()

    if path == "/":
        listing = _ok(service.list_providers())
        pending = _ok(service.pending_restart()).get("pending", False)
        rows = "".join(_row(item) for item in listing["providers"]) or (
            "<tr><td colspan='5'>No custom providers yet.</td></tr>"
        )
        banner = (
            "<p class='warn'>Registry changed since the last install. "
            "Apply a build, install, then restart Langflow Desktop.</p>"
            if pending
            else ""
        )
        return (
            _layout(
                "Providers",
                f"{banner}<table><thead><tr>"
                "<th>Display name</th><th>Id</th><th>Canonical name</th>"
                "<th>Base URL</th><th></th></tr></thead><tbody>"
                f"{rows}</tbody></table>",
                nav=nav,
            ),
            HTTPStatus.OK,
        )

    if path == "/add":
        if method == "GET":
            return (
                _layout(
                    "Add provider",
                    _form(token, "/add", "Add provider", _add_fields()),
                    nav=nav,
                ),
                HTTPStatus.OK,
            )
        fields = _fields(environ)
        created = _ok(
            service.add_provider(
                fields.get("display_name", ""),
                base_url=fields.get("base_url") or None,
                auth_header_name=fields.get("auth_header_name") or None,
            )
        )
        provider = created["provider"]
        note = (
            f"<p>Created <code>{html.escape(provider['id'])}</code> "
            f"(canonical <code>{html.escape(provider['canonical_name'])}</code>). "
            "API keys remain in Langflow credentials.</p>"
        )
        return _layout("Added", note + _back(), nav=nav), HTTPStatus.OK

    if path.startswith("/edit/"):
        provider_id = path.removeprefix("/edit/")
        current = Registry.load(service.registry_path).get(provider_id)
        if method == "GET":
            form = _form(
                token,
                path,
                "Save",
                _edit_fields(
                    current.display_name,
                    current.base_url,
                    current.auth_header_name,
                ),
            )
            return _layout("Edit provider", form, nav=nav), HTTPStatus.OK
        fields = _fields(environ)
        _ok(service.rename_provider(provider_id, fields.get("display_name", "")))
        _ok(service.update_base_url(provider_id, fields.get("base_url") or None))
        _ok(
            service.update_auth_header(
                provider_id, fields.get("auth_header_name") or None
            )
        )
        return _layout(
            "Saved",
            "<p>Display name, base URL, and auth header updated.</p>" + _back(),
            nav=nav,
        ), HTTPStatus.OK

    if path.startswith("/remove/"):
        provider_id = path.removeprefix("/remove/")
        current = Registry.load(service.registry_path).get(provider_id)
        if method == "GET":
            body = (
                f"<p>Remove <strong>{html.escape(current.display_name)}</strong> "
                f"({html.escape(provider_id)})?</p>"
                "<p>Saved flows may break. Langflow credentials are not deleted.</p>"
                + _form(token, path, "Remove", _confirm())
            )
            return _layout("Remove provider", body, nav=nav), HTTPStatus.OK
        fields = _fields(environ)
        if fields.get("confirm") != "yes":
            raise RegistryError("Removal was not confirmed.")
        _ok(service.remove_provider(provider_id))
        return _layout(
            "Removed", "<p>Provider removed.</p>" + _back(), nav=nav
        ), HTTPStatus.OK

    if path == "/import":
        if method == "GET":
            form = _form(token, "/import", "Import", _import_fields(), multipart=True)
            return _layout(
                "Import", form + "<p>Duplicate ids are refused.</p>", nav=nav
            ), HTTPStatus.OK
        fields, uploads = _multipart(environ)
        if fields.get("confirm") != "yes":
            raise RegistryError("Import was not confirmed.")
        raw = uploads.get("file", b"")
        if not raw:
            raise RegistryError("Choose a JSON file to import.")
        document = json.loads(raw.decode("utf-8"))
        result = _ok(service.import_json(document))
        return (
            _layout(
                "Imported",
                f"<p>Imported {result['imported_count']} provider(s).</p>" + _back(),
                nav=nav,
            ),
            HTTPStatus.OK,
        )

    if path == "/apply":
        if method == "GET":
            preview = _ok(service.build_preview())
            if preview.get("provider_count", 0) < 1:
                raise RegistryError("Add a provider before building.")
            names = "".join(
                f"<li>{html.escape(name)}</li>" for name in preview["canonical_names"]
            )
            body = (
                f"<p>Providers: {preview['provider_count']}</p>"
                f"<p>Wheel version: <code>{html.escape(preview['version'])}</code></p>"
                f"<ul>{names}</ul>" + _form(token, "/apply", "Build wheel", _confirm())
            )
            return _layout("Apply / build", body, nav=nav), HTTPStatus.OK
        fields = _fields(environ)
        if fields.get("confirm") != "yes":
            raise RegistryError("Build was not confirmed.")
        built = _ok(service.apply_build())
        return (
            _layout(
                "Built",
                f"<p>Wheel: <code>{html.escape(built['wheel'])}</code></p>"
                "<p>Install it next, then restart Langflow Desktop.</p>" + _back(),
                nav=nav,
            ),
            HTTPStatus.OK,
        )

    if path == "/install":
        wheel_path = service.outdir
        wheels = sorted(wheel_path.glob("lfx_custom_providers-*.whl"))
        if not wheels:
            return (
                _layout(
                    "Install",
                    "<p>No wheel yet. Run Apply / build first.</p>" + _back(),
                    nav=nav,
                ),
                HTTPStatus.OK,
            )
        wheel = wheels[-1]
        if method == "GET":
            preview = _ok(service.install_wheel(wheel, dry_run=True))
            body = (
                f"<p>Wheel: <code>{html.escape(str(wheel))}</code></p>"
                f"<p>Command: <code>{html.escape(' '.join(preview['command']))}</code></p>"
                "<p>Does not quit Langflow Desktop. Restart after install.</p>"
                + _form(token, "/install", "Install", _confirm())
            )
            return _layout("Install", body, nav=nav), HTTPStatus.OK
        fields = _fields(environ)
        if fields.get("confirm") != "yes":
            raise RegistryError("Install was not confirmed.")
        installed = _ok(service.install_wheel(wheel))
        return (
            _layout(
                "Installed",
                f"<p>{html.escape(installed['message'])}</p>" + _back(),
                nav=nav,
            ),
            HTTPStatus.OK,
        )

    if path == "/diagnostics":
        wheels = sorted(service.outdir.glob("lfx_custom_providers-*.whl"))
        validate = wheels[-1] if wheels else None
        diag = service.diagnostics(validate_wheel=validate)
        restart = diag.get("pending_restart", {})
        validation = diag.get("extension_validation")
        val_text = "no wheel to validate"
        if isinstance(validation, dict):
            val_text = (
                "ok"
                if validation.get("ok")
                else ", ".join(validation.get("errors", []))
            )
        body = (
            "<dl>"
            f"<dt>Registry</dt><dd><code>{html.escape(str(service.registry_path))}</code></dd>"
            f"<dt>Target lfx</dt><dd>{html.escape(diag['target_lfx_version'])}</dd>"
            f"<dt>Desktop Python</dt><dd>{html.escape(diag['desktop_python'])} "
            f"({'found' if diag['desktop_python_exists'] else 'missing'})</dd>"
            f"<dt>Installed package</dt><dd>{html.escape(str(diag.get('installed_package_version')))}</dd>"
            f"<dt>Installed lfx</dt><dd>{html.escape(str(diag.get('installed_lfx_version')))}</dd>"
            f"<dt>Pending restart</dt><dd>{restart.get('pending')}</dd>"
            f"<dt>Wheel validation</dt><dd>{html.escape(val_text)}</dd>"
            "</dl>"
            "<p><a href='/export/download'>Export JSON</a> · "
            "<a href='/export/download?include_endpoints=1'>Export with URLs</a></p>"
        )
        return _layout("Diagnostics", body, nav=nav), HTTPStatus.OK

    return _layout("Not found", "<p>Unknown page.</p>", nav=nav), HTTPStatus.NOT_FOUND


def _ok(result: dict[str, Any]) -> dict[str, Any]:
    if not result.get("ok"):
        raise RegistryError(str(result.get("error", "Operation failed.")))
    return result


def _row(item: dict[str, Any]) -> str:
    endpoint = html.escape(item.get("base_url") or "(none stored)")
    provider_id = html.escape(item["id"])
    return (
        "<tr>"
        f"<td>{html.escape(item['display_name'])}</td>"
        f"<td><code>{provider_id}</code></td>"
        f"<td><code>{html.escape(item['canonical_name'])}</code></td>"
        f"<td>{endpoint}</td>"
        f"<td><a href='/edit/{provider_id}'>Edit</a> · <a href='/remove/{provider_id}'>Remove</a></td>"
        "</tr>"
    )


def _nav() -> str:
    return (
        "<nav><a href='/'>Providers</a> · <a href='/add'>Add</a> · "
        "<a href='/import'>Import</a> · <a href='/apply'>Apply</a> · "
        "<a href='/install'>Install</a> · <a href='/diagnostics'>Diagnostics</a></nav>"
    )


def _layout(title: str, body: str, *, nav: str = "") -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:2rem;max-width:52rem}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #ccc;padding:.4rem}"
        ".warn{background:#fff4cc;padding:.6rem}</style></head><body>"
        f"<h1>{html.escape(title)}</h1>{nav}{body}</body></html>"
    )


def _form(
    token: str, action: str, submit: str, fields: str, *, multipart: bool = False
) -> str:
    enctype = " enctype='multipart/form-data'" if multipart else ""
    return (
        f"<form method='post' action='{html.escape(action)}'{enctype}>"
        f"<input type='hidden' name='csrf_token' value='{html.escape(token)}'>"
        f"{fields}<p><button type='submit'>{html.escape(submit)}</button></p></form>"
    )


def _add_fields() -> str:
    return (
        "<p><label>Display name<br><input name='display_name' required maxlength='120'></label></p>"
        "<p><label>Base URL (optional)<br>"
        "<input name='base_url' maxlength='500'></label></p>"
        "<p><label>Auth header (optional)<br>"
        "<input name='auth_header_name' maxlength='120' "
        "placeholder='Authorization'></label></p>"
        "<p class='warn'>Secrets stay in Langflow credentials or the provider "
        "api_key_variable environment variable. The registry stores only the "
        "header name.</p>"
    )


def _edit_fields(
    display_name: str, base_url: str | None, auth_header_name: str | None
) -> str:
    return (
        "<p><label>Display name<br>"
        f"<input name='display_name' required maxlength='120' value='{html.escape(display_name)}'>"
        "</label></p>"
        "<p><label>Base URL (optional)<br>"
        f"<input name='base_url' maxlength='500' value='{html.escape(base_url or '')}'>"
        "</label></p>"
        "<p><label>Auth header (optional)<br>"
        f"<input name='auth_header_name' maxlength='120' "
        f"value='{html.escape(auth_header_name or '')}' "
        "placeholder='Authorization'></label></p>"
    )


def _confirm() -> str:
    return "<input type='hidden' name='confirm' value='yes'>"


def _import_fields() -> str:
    return (
        "<input type='hidden' name='confirm' value='yes'>"
        "<p><label>JSON file<br><input type='file' name='file' accept='application/json'></label></p>"
    )


def _back() -> str:
    return "<p><a href='/'>Back</a></p>"


def _host_allowed(environ: dict[str, Any]) -> bool:
    host = (environ.get("HTTP_HOST") or "").split(":", 1)[0].lower()
    return host in _ALLOWED_HOSTS


def _cache_request_body(environ: dict[str, Any]) -> dict[str, Any]:
    try:
        size = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        size = 0
    body = environ["wsgi.input"].read(min(size, _MAX_UPLOAD))
    environ = dict(environ)
    environ["wsgi.input"] = io.BytesIO(body)
    environ["_cached_body"] = body
    return environ


def _fields(environ: dict[str, Any]) -> dict[str, str]:
    body = environ.get("_cached_body", b"")
    if not body:
        return {}
    content_type = environ.get("CONTENT_TYPE", "")
    if "multipart/form-data" in content_type:
        parsed, _ = _multipart(environ)
        return parsed
    return dict(parse_qsl(body.decode("utf-8", errors="replace")))


def _multipart(environ: dict[str, Any]) -> tuple[dict[str, str], dict[str, bytes]]:
    body = environ.get("_cached_body", b"")
    content_type = environ.get("CONTENT_TYPE", "")
    match = re.search(r"boundary=(\"?)([^\";\s]+)\1", content_type)
    if not match:
        return {}, {}
    boundary = match.group(2).encode("utf-8")
    delimiter = b"--" + boundary
    fields: dict[str, str] = {}
    uploads: dict[str, bytes] = {}
    for part in body.split(delimiter):
        chunk = part.strip(b"\r\n")
        if not chunk or chunk == b"--":
            continue
        header_bytes, _, payload = chunk.partition(b"\r\n\r\n")
        if payload.endswith(b"\r\n"):
            payload = payload[:-2]
        headers = header_bytes.decode("utf-8", errors="replace")
        name_match = re.search(r'name="([^"]+)"', headers)
        if not name_match:
            continue
        name = name_match.group(1)
        if 'filename="' in headers:
            uploads[name] = payload
        else:
            fields[name] = payload.decode("utf-8", errors="replace")
    return fields, uploads


def _csrf_token(environ: dict[str, Any], sessions: dict[str, str]) -> str:
    sid = _cookie(environ, "lf_mgr_sid")
    if sid and sid in sessions:
        return sessions[sid]
    sid = secrets.token_urlsafe(16)
    sessions[sid] = secrets.token_urlsafe(32)
    environ["_new_session"] = sid
    return sessions[sid]


def _csrf_ok(environ: dict[str, Any], sessions: dict[str, str]) -> bool:
    sid = _cookie(environ, "lf_mgr_sid")
    if not sid or sid not in sessions:
        return False
    fields = _fields(environ)
    return secrets.compare_digest(fields.get("csrf_token", ""), sessions[sid])


def _cookie(environ: dict[str, Any], name: str) -> str | None:
    header = environ.get("HTTP_COOKIE", "")
    for part in header.split(";"):
        key, _, value = part.strip().partition("=")
        if key == name:
            return value
    return None


def _html(
    start_response: Callable[..., Any],
    status: HTTPStatus,
    body: str,
    environ: dict[str, Any],
    sessions: dict[str, str],
) -> list[bytes]:
    headers = [("Content-Type", "text/html; charset=utf-8")]
    sid = environ.get("_new_session")
    if isinstance(sid, str):
        headers.append(
            ("Set-Cookie", f"lf_mgr_sid={sid}; Path=/; HttpOnly; SameSite=Strict")
        )
    data = body.encode("utf-8")
    headers.append(("Content-Length", str(len(data))))
    start_response(f"{status.value} {status.phrase}", headers)
    return [data]


def _bytes(
    start_response: Callable[..., Any],
    status: HTTPStatus,
    data: bytes,
    headers: list[tuple[str, str]],
) -> list[bytes]:
    headers = list(headers) + [("Content-Length", str(len(data)))]
    start_response(f"{status.value} {status.phrase}", headers)
    return [data]
