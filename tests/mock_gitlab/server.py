"""Loopback GitLab API v4 stand-in. Shares repository layout with mock_github."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlparse

from mock_github.server import MockGitHub, MockRepo, SHA_OLD

__all__ = ["MockGitLab", "SHA_OLD"]


class MockGitLab(MockGitHub):
    """GitLab API v4 handler over the same in-memory repos."""

    def start(self) -> str:
        handler = _handler_factory(self)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        port = self._httpd.server_address[1]
        return f"127.0.0.1:{port}"


def _handler_factory(server: MockGitLab):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self):  # noqa: N802
            self._dispatch("GET")

        def do_POST(self):  # noqa: N802
            self._dispatch("POST")

        def log_message(self, fmt, *args):  # noqa: A003
            return

        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            token = self.headers.get("Private-Token", "")
            server.log.append(
                {
                    "method": method,
                    "path": parsed.path,
                    "query": parsed.query,
                    "authorization": token,
                }
            )
            if method != "GET":
                self._send(405, {"message": "writes are disabled"})
                return
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            if len(parts) < 4 or parts[0] != "api" or parts[1] != "v4" or parts[2] != "projects":
                self._send(404, {"message": "not found"})
                return
            project_id = unquote(parts[3])
            if "/" not in project_id:
                self._send(404, {"message": "not found"})
                return
            owner_repo = tuple(project_id.split("/", 1))
            if len(owner_repo) != 2:
                self._send(404, {"message": "not found"})
                return
            repo = server.repos.get(owner_repo)
            if repo is None:
                self._send(404, {"message": "not found"})
                return
            if repo.private and token != repo.token:
                self._send(401, {"message": "401 Unauthorized"})
                return
            tail = parts[4:]
            if tail[:2] == ["repository", "commits"] and len(tail) == 3:
                self._commit(repo, tail[2])
                return
            if (
                tail[:2] == ["repository", "tree"]
                and len(tail) == 2
                and "recursive=true" in parsed.query
            ):
                query = parse_qs(parsed.query)
                ref = unquote(query.get("ref", [""])[0])
                self._tree(repo, ref)
                return
            if (
                tail[:2] == ["repository", "files"]
                and len(tail) >= 3
                and tail[-1] == "raw"
            ):
                query = parse_qs(parsed.query)
                ref = unquote(query.get("ref", [""])[0])
                path = "/".join(tail[2:-1])
                self._raw(repo, ref, unquote(path))
                return
            self._send(404, {"message": "not found"})

        def _commit(self, repo: MockRepo, ref: str) -> None:
            sha = repo.branches.get(ref, ref if ref in repo.files else None)
            if sha is None:
                self._send(404, {"message": "not found"})
                return
            self._send(200, {"id": sha, "message": "test"})

        def _tree(self, repo: MockRepo, ref: str) -> None:
            sha = repo.branches.get(ref, ref if ref in repo.files else None)
            if sha is None:
                self._send(404, {"message": "not found"})
                return
            files = repo.files.get(sha, {})
            entries: list[dict] = []
            directories: set[str] = set()
            for path in sorted(files):
                pieces = path.split("/")
                for index in range(1, len(pieces)):
                    directories.add("/".join(pieces[:index]))
                entries.append(
                    {
                        "path": path,
                        "mode": "100644",
                        "type": "blob",
                        "id": "b" * 40,
                    }
                )
            for directory in sorted(directories):
                entries.append(
                    {"path": directory, "mode": "040000", "type": "tree", "id": "c" * 40}
                )
            self.send_response(200)
            body = json.dumps(entries).encode("utf-8")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _raw(self, repo: MockRepo, ref: str, path: str) -> None:
            sha = repo.branches.get(ref, ref if ref in repo.files else None)
            if sha is None:
                self._send(404, {"message": "not found"})
                return
            data = repo.files.get(sha, {}).get(path)
            if data is None:
                self._send(404, {"message": "not found"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler