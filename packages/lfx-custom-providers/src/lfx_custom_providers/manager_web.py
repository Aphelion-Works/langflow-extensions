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
from lfx_custom_providers.protocol import PROTOCOL_CLAUDE, PROTOCOL_OPENAI
from lfx_custom_providers.registry import Registry, RegistryError

_MAX_UPLOAD = 256_000
_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]"})

_STYLES = """
:root {
  color-scheme: light;
  --canvas: #f4f4f5;
  --surface: #ffffff;
  --border: #e4e4e7;
  --text: #18181b;
  --muted: #71717a;
  --primary: #2563eb;
  --primary-hover: #1d4ed8;
  --warn-bg: #fffbeb;
  --warn-border: #fde68a;
  --radius: 6px;
  --shadow: 0 1px 2px rgba(24, 24, 27, 0.05);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI",
    sans-serif;
  font-size: 14px;
  line-height: 1.5;
  color: var(--text);
  background: var(--canvas);
}
.shell { max-width: 56rem; margin: 0 auto; padding: 1.5rem 1.25rem 2.5rem; }
.topbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1.25rem;
}
.brand { font-weight: 600; font-size: 1rem; letter-spacing: -0.02em; }
.brand span { color: var(--muted); font-weight: 500; }
nav { display: flex; flex-wrap: wrap; gap: 0.2rem; }
nav a {
  color: var(--muted);
  text-decoration: none;
  padding: 0.35rem 0.65rem;
  border-radius: var(--radius);
  font-weight: 500;
  font-size: 13px;
}
nav a:hover {
  color: var(--text);
  background: var(--surface);
  box-shadow: var(--shadow);
}
nav a.nav-primary {
  background: var(--primary);
  color: #fff !important;
}
nav a.nav-primary:hover {
  background: var(--primary-hover);
  color: #fff !important;
  text-decoration: none;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: var(--shadow);
  padding: 1.25rem 1.5rem;
}
h1 {
  margin: 0 0 1rem;
  font-size: 1.25rem;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.warn {
  background: var(--warn-bg);
  border: 1px solid var(--warn-border);
  border-radius: var(--radius);
  padding: 0.75rem 1rem;
  margin: 0 0 1rem;
  color: #92400e;
  font-size: 13px;
}
.table { width: 100%; border-collapse: collapse; font-size: 13px; }
.table th {
  text-align: left;
  font-weight: 500;
  color: var(--muted);
  padding: 0.55rem 0.75rem;
  border-bottom: 1px solid var(--border);
  background: #fafafa;
}
.table td {
  padding: 0.65rem 0.75rem;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
.table tr:last-child td { border-bottom: none; }
.table code {
  font-size: 12px;
  background: #f4f4f5;
  padding: 0.12rem 0.35rem;
  border-radius: 4px;
}
a { color: var(--primary); text-decoration: none; }
a:hover { color: var(--primary-hover); text-decoration: underline; }
.actions a { margin-right: 0.65rem; }
.field { margin-bottom: 1rem; }
.field label {
  display: block;
  font-weight: 500;
  margin-bottom: 0.35rem;
  font-size: 13px;
}
.field input[type="text"],
.field input:not([type]) {
  width: 100%;
  max-width: 28rem;
  padding: 0.5rem 0.65rem;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  font: inherit;
  background: var(--surface);
}
.field input[type="file"] { font-size: 13px; }
.field input:focus {
  outline: 2px solid rgba(37, 99, 235, 0.25);
  outline-offset: 0;
  border-color: var(--primary);
}
.btn {
  display: inline-flex;
  align-items: center;
  font: inherit;
  font-weight: 500;
  font-size: 13px;
  padding: 0.5rem 1rem;
  border-radius: var(--radius);
  border: 1px solid transparent;
  cursor: pointer;
}
.btn-primary { background: var(--primary); color: #fff; }
.btn-primary:hover { background: var(--primary-hover); }
.form-actions { margin-top: 1.25rem; }
dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.4rem 1.25rem;
  margin: 0;
  font-size: 13px;
}
dt { color: var(--muted); font-weight: 500; }
dd { margin: 0; word-break: break-all; }
.error { color: #b91c1c; }
ul { margin: 0.5rem 0; padding-left: 1.25rem; }
.muted { color: var(--muted); font-size: 13px; }
"""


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
            f"Providers on http://{host}:{port}/\n"
            "Restart Langflow Desktop after Save.\n"
            "Press Ctrl+C to stop.",
            file=sys.stderr,
        )
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.", file=sys.stderr)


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
            "<tr><td colspan='6'>No custom providers yet.</td></tr>"
        )
        banner = (
            "<p class='warn'>Providers changed since the last save. "
            "Use Save, then restart Langflow Desktop.</p>"
            if pending
            else ""
        )
        save_action = ""
        if listing["providers"]:
            save_action = (
                "<div class='form-actions'><a href='/save' class='btn btn-primary'>"
                "Save to Desktop</a></div>"
            )
        return (
            _layout(
                "Providers",
                f"{banner}<table class='table'><thead><tr>"
                "<th>Display name</th><th>Id</th><th>Canonical name</th>"
                "<th>Protocol</th><th>Base URL</th><th></th></tr></thead><tbody>"
                f"{rows}</tbody></table>{save_action}",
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
                protocol=fields.get("protocol") or None,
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
                    current.protocol,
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
        _ok(service.update_protocol(provider_id, fields.get("protocol") or None))
        return _layout(
            "Saved",
            "<p>Display name, base URL, protocol, and auth header updated.</p>"
            + _back(),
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

    if path == "/save":
        preview = _ok(service.build_preview())
        if preview.get("provider_count", 0) < 1:
            raise RegistryError("Add a provider before saving.")
        if method == "GET":
            body = (
                "<p>Build from the saved registry and install into the Langflow "
                "Desktop environment. This does not quit Langflow.</p>"
                + _form(token, "/save", "Save", _confirm())
            )
            return _layout("Save", body, nav=nav), HTTPStatus.OK
        fields = _fields(environ)
        if fields.get("confirm") != "yes":
            raise RegistryError("Save was not confirmed.")
        saved = _ok(service.save_to_desktop())
        return (
            _layout(
                "Saved",
                f"<p>{html.escape(saved['message'])}</p>"
                f"<p class='muted'>Version <code>{html.escape(saved['version'])}</code></p>"
                + _back(),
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
    protocol = item.get("protocol") or PROTOCOL_OPENAI
    protocol_label = (
        "Claude-compatible" if protocol == PROTOCOL_CLAUDE else "OpenAI-compatible"
    )
    return (
        "<tr>"
        f"<td>{html.escape(item['display_name'])}</td>"
        f"<td><code>{provider_id}</code></td>"
        f"<td><code>{html.escape(item['canonical_name'])}</code></td>"
        f"<td>{html.escape(protocol_label)}</td>"
        f"<td>{endpoint}</td>"
        f"<td class='actions'><a href='/edit/{provider_id}'>Edit</a>"
        f"<a href='/remove/{provider_id}'>Remove</a></td>"
        "</tr>"
    )


def _nav() -> str:
    return (
        "<nav>"
        "<a href='/'>Providers</a>"
        "<a href='/add'>Add</a>"
        "<a href='/import'>Import</a>"
        "<a href='/save' class='nav-primary'>Save</a>"
        "<a href='/diagnostics'>Diagnostics</a>"
        "</nav>"
    )


def _layout(title: str, body: str, *, nav: str = "") -> str:
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{html.escape(title)} — Providers</title>"
        f"<style>{_STYLES}</style></head><body>"
        "<div class='shell'>"
        "<header class='topbar'>"
        "<div class='brand'>Providers</div>"
        f"{nav}</header>"
        f"<main class='card'><h1>{html.escape(title)}</h1>{body}</main>"
        "</div></body></html>"
    )


def _form(
    token: str, action: str, submit: str, fields: str, *, multipart: bool = False
) -> str:
    enctype = " enctype='multipart/form-data'" if multipart else ""
    return (
        f"<form method='post' action='{html.escape(action)}'{enctype}>"
        f"<input type='hidden' name='csrf_token' value='{html.escape(token)}'>"
        f"{fields}<div class='form-actions'>"
        f"<button type='submit' class='btn btn-primary'>{html.escape(submit)}</button>"
        "</div></form>"
    )


def _protocol_select(selected: str = PROTOCOL_OPENAI) -> str:
    openai_selected = " selected" if selected != PROTOCOL_CLAUDE else ""
    claude_selected = " selected" if selected == PROTOCOL_CLAUDE else ""
    return (
        "<div class='field'><label for='protocol'>Protocol</label>"
        "<select id='protocol' name='protocol'>"
        f"<option value='{PROTOCOL_OPENAI}'{openai_selected}>OpenAI-compatible</option>"
        f"<option value='{PROTOCOL_CLAUDE}'{claude_selected}>Claude-compatible</option>"
        "</select>"
        "<p class='hint'>OpenAI-compatible uses /v1/chat/completions. "
        "Claude-compatible uses /v1/messages and sends anthropic-version.</p>"
        "</div>"
    )


def _add_fields() -> str:
    return (
        "<div class='field'><label for='display_name'>Display name</label>"
        "<input id='display_name' name='display_name' required maxlength='120'>"
        "</div>"
        + _protocol_select()
        + "<div class='field'><label for='base_url'>Base URL (optional)</label>"
        "<input id='base_url' name='base_url' maxlength='500' "
        "placeholder='http://127.0.0.1:8000/v1'></div>"
        "<div class='field'><label for='auth_header_name'>Auth header (optional)</label>"
        "<input id='auth_header_name' name='auth_header_name' maxlength='120' "
        "placeholder='Authorization'>"
        "<p class='hint'>Default is Authorization as Bearer. Use a vendor header "
        "name for raw token authentication.</p></div>"
        "<p class='warn'>Secrets stay in Langflow credentials or the provider "
        "api_key_variable environment variable. The registry stores only the "
        "header name.</p>"
    )


def _edit_fields(
    display_name: str,
    base_url: str | None,
    auth_header_name: str | None,
    protocol: str = PROTOCOL_OPENAI,
) -> str:
    return (
        "<div class='field'><label for='display_name'>Display name</label>"
        f"<input id='display_name' name='display_name' required maxlength='120' "
        f"value='{html.escape(display_name)}'></div>"
        + _protocol_select(protocol)
        + "<div class='field'><label for='base_url'>Base URL (optional)</label>"
        f"<input id='base_url' name='base_url' maxlength='500' "
        f"value='{html.escape(base_url or '')}'></div>"
        "<div class='field'><label for='auth_header_name'>Auth header (optional)</label>"
        f"<input id='auth_header_name' name='auth_header_name' maxlength='120' "
        f"value='{html.escape(auth_header_name or '')}' "
        "placeholder='Authorization'></div>"
    )


def _confirm() -> str:
    return "<input type='hidden' name='confirm' value='yes'>"


def _import_fields() -> str:
    return (
        "<input type='hidden' name='confirm' value='yes'>"
        "<div class='field'><label for='import_file'>JSON file</label>"
        "<input id='import_file' type='file' name='file' accept='application/json'>"
        "</div>"
    )


def _back() -> str:
    return "<p class='muted'><a href='/'>← Back to providers</a></p>"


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
