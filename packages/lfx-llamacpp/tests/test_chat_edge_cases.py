"""Additional chat and SSE paths for line coverage."""

from __future__ import annotations

import json
from unittest.mock import patch

import httpx
import pytest
from lfx.utils.ssrf_protection import SSRFProtectionError
from lfx_llamacpp.chat import (
    authorization_value,
    complete_chat,
    iter_sse_content,
    stream_chat,
)
from openai_server import OpenAICompatibleServer

SECRET = "llamacpp-test-key"


def test_authorization_value_prefers_key_over_placeholder() -> None:
    assert authorization_value("real-key", unauthenticated=True) == "real-key"
    assert authorization_value(None, unauthenticated=False) is None


def test_complete_chat_times_out() -> None:
    with OpenAICompatibleServer(token="slow", sleep_seconds=1) as server:
        with pytest.raises(ValueError, match="timed out"):
            complete_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
                timeout=0.15,
            )


def test_complete_chat_rejects_invalid_json_body() -> None:
    with OpenAICompatibleServer(token="unused", chat_body=b"not-json") as server:
        with pytest.raises(ValueError, match="not valid JSON"):
            complete_chat(
                server.base_url, "shared-model", [{"role": "user", "content": "hi"}]
            )


@pytest.mark.parametrize(
    ("payload", "pattern"),
    [
        ({"choices": []}, "did not include a choice"),
        ({"choices": [{"message": "bad"}]}, "assistant message"),
        ('"not-an-object"', "not a JSON object"),
    ],
)
def test_complete_chat_rejects_malformed_assistant_payload(
    payload: object, pattern: str
) -> None:
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    with OpenAICompatibleServer(token="unused", chat_body=body) as server:
        with pytest.raises(ValueError, match=pattern):
            complete_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
            )


def test_complete_chat_redirect_and_http_error() -> None:
    with OpenAICompatibleServer(
        token="unused", redirect_to="http://127.0.0.1:9/stolen"
    ) as server:
        with pytest.raises(ValueError, match="redirect"):
            complete_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
            )
    with OpenAICompatibleServer(token="unused", status=502) as server:
        with pytest.raises(ValueError, match="HTTP 502"):
            complete_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
            )


def test_complete_chat_ssrf_and_invalid_root() -> None:
    with pytest.raises(ValueError, match="SSRF"):
        complete_chat(
            "http://10.0.0.5/v1",
            "shared-model",
            [{"role": "user", "content": "hi"}],
        )
    with pytest.raises(ValueError, match="base URL"):
        complete_chat("", "shared-model", [{"role": "user", "content": "hi"}])


def test_complete_chat_refuses_env_sourced_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLAMACPP_API_KEY", SECRET)
    monkeypatch.delenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", raising=False)
    with OpenAICompatibleServer(token="unused", required_token=SECRET) as server:
        with pytest.raises(ValueError, match="Refusing to send"):
            complete_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
                api_key=SECRET,
            )


def test_complete_chat_request_error_is_wrapped() -> None:
    with patch(
        "lfx_llamacpp.chat.ssrf_safe_httpx_post",
        side_effect=httpx.RequestError(
            "boom", request=httpx.Request("GET", "http://x")
        ),
    ):
        with pytest.raises(ValueError, match="failed before a response"):
            complete_chat(
                "http://127.0.0.1:9/v1",
                "shared-model",
                [{"role": "user", "content": "hi"}],
            )


def test_stream_chat_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    with OpenAICompatibleServer(
        token="unused", redirect_to="http://127.0.0.1:9/stolen"
    ) as server:
        with pytest.raises(ValueError, match="redirect"):
            list(
                stream_chat(
                    server.base_url,
                    "shared-model",
                    [{"role": "user", "content": "hi"}],
                )
            )
    with OpenAICompatibleServer(token="unused", required_token=SECRET) as server:
        with pytest.raises(ValueError, match="HTTP 401"):
            list(
                stream_chat(
                    server.base_url,
                    "shared-model",
                    [{"role": "user", "content": "hi"}],
                )
            )
    monkeypatch.setenv("LLAMACPP_API_KEY", SECRET)
    monkeypatch.delenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", raising=False)
    with OpenAICompatibleServer(token="unused") as server:
        with pytest.raises(ValueError, match="Refusing to send"):
            list(
                stream_chat(
                    server.base_url,
                    "shared-model",
                    [{"role": "user", "content": "hi"}],
                    api_key=SECRET,
                )
            )
    with patch(
        "lfx_llamacpp.chat.ssrf_protected_httpx_client_kwargs_for_url",
        side_effect=SSRFProtectionError("blocked"),
    ):
        with pytest.raises(ValueError, match="blocked"):
            list(
                stream_chat(
                    "http://127.0.0.1:9/v1",
                    "shared-model",
                    [{"role": "user", "content": "hi"}],
                )
            )


def test_iter_sse_content_skips_non_data_and_bad_chunks() -> None:
    lines = iter(
        [
            ": comment",
            "data:",
            'data: "plain-string"',
            'data: {"choices":["bad"]}',
            'data: {"choices":[{"delta":"bad"}]}',
            'data: {"choices":[{"delta":{"content":""}}]}',
            'data: {"choices":[{"delta":{"content":"ok"}}]}',
            "data: [DONE]",
        ]
    )
    assert list(iter_sse_content(lines)) == ["ok"]
