"""Local Claude-compatible server for tests. It never opens a public port."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from openai_server import RecordedRequest


class ClaudeCompatibleServer:
    def __init__(
        self,
        *,
        reply_text: str,
        model_ids: list[str] | None = None,
        required_token: str | None = None,
        required_header_name: str = "x-api-key",
    ) -> None:
        self.reply_text = reply_text
        self.model_ids = model_ids if model_ids is not None else ["claude-test"]
        self.required_token = required_token
        self.required_header_name = required_header_name
        self.requests: list[RecordedRequest] = []
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        assert self._httpd is not None
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}/v1"

    def __enter__(self) -> ClaudeCompatibleServer:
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
                    if key.lower() not in {"host", "content-length", "connection"}
                }
                server.requests.append(
                    RecordedRequest(
                        path,
                        authorization,
                        body,
                        extra_headers=extra_headers,
                    )
                )
                if self.headers.get("anthropic-version") is None and path.endswith(
                    "/messages"
                ):
                    self._send(
                        400,
                        b'{"error":"missing anthropic-version"}',
                        "application/json",
                    )
                    return
                if server.required_token:
                    header_value = self.headers.get(server.required_header_name)
                    if header_value != server.required_token:
                        self._send(401, b'{"error":"unauthorized"}', "application/json")
                        return
                if path == "/v1/models":
                    payload = json.dumps(
                        {
                            "data": [{"id": model_id} for model_id in server.model_ids],
                        }
                    ).encode()
                    self._send(200, payload, "application/json")
                    return
                if path == "/v1/messages":
                    incoming = json.loads(body.decode() or "{}")
                    if incoming.get("stream"):
                        self._send(
                            200, _claude_sse(server.reply_text), "text/event-stream"
                        )
                        return
                    payload = json.dumps(
                        {
                            "content": [
                                {"type": "text", "text": server.reply_text},
                            ],
                            "role": "assistant",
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


def _claude_sse(text: str) -> bytes:
    payload = {
        "type": "content_block_delta",
        "delta": {"type": "text_delta", "text": text},
    }
    return f"data: {json.dumps(payload)}\n\ndata: [DONE]\n\n".encode()
