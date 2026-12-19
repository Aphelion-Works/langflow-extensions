"""Loopback GitHub REST stand-in. It records every method and never writes."""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

SHA_OLD = "1111111111111111111111111111111111111111"
SHA_NEW = "2222222222222222222222222222222222222222"


class MockRepo:
    def __init__(self, *, private: bool = False, token: str | None = None) -> None:
        self.private = private
        self.token = token
        self.branches = {"main": SHA_OLD}
        self.files: dict[str, dict[str, bytes]] = {SHA_OLD: {}, SHA_NEW: {}}
        self.extra_entries: list[dict] = []
        self.symlink_paths: set[str] = set()
        self.submodule_paths: set[str] = set()
        self.truncated = False
        self.file_override = None


class MockGitHub:
    def __init__(self) -> None:
        self.repos: dict[tuple[str, str], MockRepo] = {}
        self.log: list[dict[str, str]] = []
        self.delay_seconds = 0.0
        self.force_status: int | None = None
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def add_repo(self, owner: str, repo: str, **kwargs) -> MockRepo:
        state = MockRepo(**kwargs)
        self.repos[(owner, repo)] = state
        return state

    def start(self) -> str:
        handler = _handler_factory(self)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        port = self._httpd.server_address[1]
        return f"127.0.0.1:{port}"

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def methods(self) -> list[str]:
        return [entry["method"] for entry in self.log]


def _handler_factory(server: MockGitHub):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):  # noqa: N802
            self._dispatch("GET")

        def do_POST(self):  # noqa: N802
            self._dispatch("POST")

        def do_PUT(self):  # noqa: N802
            self._dispatch("PUT")

        def do_PATCH(self):  # noqa: N802
            self._dispatch("PATCH")

        def do_DELETE(self):  # noqa: N802
            self._dispatch("DELETE")

        def log_message(self, fmt, *args):  # noqa: A003
            return

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            authorization = self.headers.get("Authorization", "")
            server.log.append({"method": method, "path": parsed.path, "query": parsed.query, "authorization": authorization})
            if server.delay_seconds:
                import time

                time.sleep(server.delay_seconds)
            if method != "GET":
                self._send(405, {"message": "writes are disabled"})
                return
            if server.force_status == 429:
                body = b'{"message":"API rate limit exceeded"}'
                self.send_response(429)
                self.send_header("Content-Type", "application/json")
                self.send_header("Retry-After", "9")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if server.force_status == 302:
                self.send_response(302)
                self.send_header("Location", "https://evil.example/steal?access_token=token-alpha")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if server.force_status is not None:
                self._send(server.force_status, {"message": "forced failure"})
                return
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            if len(parts) < 4 or parts[0] != "repos":
                self._send(404, {"message": "not found"})
                return
            repo = server.repos.get((parts[1], parts[2]))
            if repo is None:
                self._send(404, {"message": "not found"})
                return
            if repo.private and authorization != f"Bearer {repo.token}":
                self._send(401, {"message": "Requires authentication"})
                return
            if parts[3] == "commits" and len(parts) == 5:
                self._commit(repo, parts[4])
                return
            if parts[3] == "git" and len(parts) == 6 and parts[4] == "trees":
                self._tree(repo, parts[5])
                return
            if parts[3] == "contents" and len(parts) >= 5:
                query = parse_qs(parsed.query)
                ref = unquote(query.get("ref", [""])[0])
                path = "/".join(parts[4:])
                self._contents(repo, ref, path)
                return
            self._send(404, {"message": "not found"})

        def _commit(self, repo: MockRepo, ref: str) -> None:
            sha = repo.branches.get(ref, ref if ref in repo.files else None)
            if sha is None:
                self._send(404, {"message": "No commit found"})
                return
            self._send(200, {"sha": sha, "commit": {"message": "test"}})

        def _tree(self, repo: MockRepo, ref: str) -> None:
            sha = repo.branches.get(ref, ref if ref in repo.files else None)
            if sha is None:
                self._send(404, {"message": "No tree"})
                return
            files = repo.files.get(sha, {})
            entries: list[dict] = []
            directories: set[str] = set()
            for path, data in sorted(files.items()):
                pieces = path.split("/")
                for index in range(1, len(pieces)):
                    directories.add("/".join(pieces[:index]))
                entries.append(
                    {
                        "path": path,
                        "mode": "100644",
                        "type": "blob",
                        "sha": "b" * 40,
                        "size": len(data),
                    }
                )
            for directory in sorted(directories):
                entries.append({"path": directory, "mode": "040000", "type": "tree", "sha": "c" * 40})
            entries.extend(repo.extra_entries)
            self._send(200, {"sha": sha, "truncated": repo.truncated, "tree": entries})

        def _contents(self, repo: MockRepo, ref: str, path: str) -> None:
            sha = repo.branches.get(ref, ref if ref in repo.files else None)
            if sha is None:
                self._send(404, {"message": "No commit"})
                return
            if path in repo.symlink_paths:
                self._send(200, {"type": "symlink", "path": path, "size": 0})
                return
            if path in repo.submodule_paths:
                self._send(200, {"type": "submodule", "path": path, "size": 0})
                return
            data = None
            if repo.file_override is not None:
                data = repo.file_override(sha, path, self.headers.get("Authorization", ""))
            if data is None:
                data = repo.files.get(sha, {}).get(path)
            if data is None:
                self._send(404, {"message": "Not Found"})
                return
            self._send(
                200,
                {
                    "type": "file",
                    "encoding": "base64",
                    "size": len(data),
                    "path": path,
                    "content": base64.b64encode(data).decode("ascii"),
                    "sha": "d" * 40,
                },
                etag=f'"{sha}-{path}"',
            )

        def _send(self, status: int, payload: dict, etag: str | None = None) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if etag:
                self.send_header("ETag", etag)
            self.end_headers()
            self.wfile.write(body)

    return Handler
