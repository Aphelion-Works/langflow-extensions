"""Local OpenAI-compatible server for tests. It never opens a public port."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class RecordedRequest:
    def __init__(
        self,
        path: str,
        authorization: str | None,
        body: bytes,
        *,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.path = path
        self.authorization = authorization
        self.body = body
        self.extra_headers = extra_headers or {}

    def json(self) -> Any:
        return json.loads(self.body.decode())


class OpenAICompatibleServer:
    def __init__(
        self,
        *,
        token: str,
        model_ids: list[str] | None = None,
        required_token: str | None = None,
        required_header_name: str | None = None,
        status: int = 200,
    ) -> None:
        self.token = token
        self.model_ids = model_ids if model_ids is not None else ["shared-model"]
        self.required_token = required_token
        self.required_header_name = required_header_name
        self.status = status
        self.requests: list[RecordedRequest] = []
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        assert self._httpd is not None
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}/v1"

    def __enter__(self) -> OpenAICompatibleServer:
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:  # noqa: N802
                self._handle()

            def do_POST(self) -> None:  # noqa: N802
                self._handle()

            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length", "0") or "0")
                body = self.rfile.read(length) if length else b""
                path = self.path.split("?", 1)[0]
                authorization = self.headers.get("Authorization")
                extra_headers = {
                    key: value
                    for key, value in self.headers.items()
                    if key.lower() != "authorization"
                    and key.lower() not in {"host", "content-length", "connection"}
                }
                server.requests.append(
                    RecordedRequest(
                        path,
                        authorization,
                        body,
                        extra_headers=extra_headers,
                    )
                )
                if server.required_token and server.required_header_name:
                    header_value = self.headers.get(server.required_header_name)
                    if header_value != server.required_token:
                        payload = b'{"error":"unauthorized"}'
                        self.send_response(401)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(payload)))
                        self.end_headers()
                        self.wfile.write(payload)
                        return
                elif (
                    server.required_token
                    and authorization != f"Bearer {server.required_token}"
                ):
                    payload = b'{"error":"unauthorized"}'
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if server.status != 200:
                    payload = b'{"error":"unavailable"}'
                    self.send_response(server.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if path == "/v1/models":
                    payload = json.dumps(
                        {
                            "object": "list",
                            "data": [{"id": model_id} for model_id in server.model_ids],
                        }
                    ).encode()
                    self._send(200, payload, "application/json")
                    return
                if path == "/v1/chat/completions":
                    incoming = json.loads(body.decode() or "{}")
                    if incoming.get("stream"):
                        self._send(200, _sse(server.token), "text/event-stream")
                        return
                    message = {"role": "assistant", "content": server.token}
                    payload = json.dumps(
                        {
                            "choices": [
                                {
                                    "index": 0,
                                    "message": message,
                                    "finish_reason": "stop",
                                }
                            ]
                        }
                    ).encode()
                    self._send(200, payload, "application/json")
                    return
                self._send(404, b'{"error":"not found"}', "application/json")

            def _send(self, status: int, payload: bytes, content_type: str) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: object) -> None:
                return

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()


def _sse(token: str) -> bytes:
    payload = {
        "choices": [{"index": 0, "delta": {"content": token}, "finish_reason": None}]
    }
    return f"data: {json.dumps(payload)}\n\ndata: [DONE]\n\n".encode()
