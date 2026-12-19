"""Local OpenAI-compatible server for tests. It never opens a public port."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class RecordedRequest:
    def __init__(self, path: str, authorization: str | None, body: bytes) -> None:
        self.path = path
        self.authorization = authorization
        self.body = body

    def json(self) -> Any:
        return json.loads(self.body.decode())


class OpenAICompatibleServer:
    def __init__(
        self,
        *,
        token: str,
        model_ids: list[str] | None = None,
        required_token: str | None = None,
        status: int = 200,
        models_body: bytes | None = None,
        chat_body: bytes | None = None,
        sleep_seconds: float = 0,
        redirect_to: str | None = None,
    ) -> None:
        self.token = token
        self.model_ids = model_ids if model_ids is not None else ["shared-model"]
        self.required_token = required_token
        self.status = status
        self.models_body = models_body
        self.chat_body = chat_body
        self.sleep_seconds = sleep_seconds
        self.redirect_to = redirect_to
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
                if server.sleep_seconds:
                    import time

                    time.sleep(server.sleep_seconds)
                length = int(self.headers.get("Content-Length", "0") or "0")
                body = self.rfile.read(length) if length else b""
                path = self.path.split("?", 1)[0]
                authorization = self.headers.get("Authorization")
                server.requests.append(RecordedRequest(path, authorization, body))
                if server.redirect_to:
                    self.send_response(302)
                    self.send_header("Location", server.redirect_to)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if (
                    server.required_token
                    and authorization != f"Bearer {server.required_token}"
                ):
                    payload = json.dumps(
                        {"error": "unauthorized", "echo": authorization or ""}
                    ).encode()
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if server.status != 200:
                    payload = b'{"error":"bad gateway"}'
                    self.send_response(server.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if path == "/v1/models":
                    payload = (
                        server.models_body
                        if server.models_body is not None
                        else json.dumps(
                            {
                                "object": "list",
                                "data": [
                                    {"id": model_id} for model_id in server.model_ids
                                ],
                            }
                        ).encode()
                    )
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                if path == "/v1/chat/completions":
                    self._chat(body)
                    return
                payload = b'{"error":"not found"}'
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def _chat(self, body: bytes) -> None:
                if server.chat_body is not None:
                    payload = server.chat_body
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                try:
                    incoming = json.loads(body.decode() or "{}")
                except ValueError:
                    incoming = {}
                if incoming.get("stream"):
                    payload = _sse(server.token)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                message: dict[str, Any]
                if incoming.get("tools"):
                    message = {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_ping",
                                "type": "function",
                                "function": {
                                    "name": "ping",
                                    "arguments": '{"value":1}',
                                },
                            }
                        ],
                    }
                    finish = "tool_calls"
                else:
                    message = {"role": "assistant", "content": server.token}
                    finish = "stop"
                payload = json.dumps(
                    {
                        "id": "chatcmpl-test",
                        "object": "chat.completion",
                        "choices": [
                            {"index": 0, "message": message, "finish_reason": finish}
                        ],
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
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
    chunks = []
    for part in (token[:1], token[1:]):
        if not part:
            continue
        payload = {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "choices": [
                {"index": 0, "delta": {"content": part}, "finish_reason": None}
            ],
        }
        chunks.append(f"data: {json.dumps(payload)}\n\n")
    chunks.append("data: [DONE]\n\n")
    return "".join(chunks).encode()
