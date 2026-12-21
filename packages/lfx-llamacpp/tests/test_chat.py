"""Chat requests reach the configured server and nobody else's key."""

from __future__ import annotations

import json

import pytest
from lfx_llamacpp.chat import (
    UNAUTHENTICATED_PLACEHOLDER,
    complete_chat,
    iter_sse_content,
    stream_chat,
)
from lfx_llamacpp.redaction import redact_text
from openai_server import OpenAICompatibleServer

SECRET = "llamacpp-test-key"
OTHER_SECRET = "llamacpp-other-key"


def test_same_model_id_stays_on_the_selected_server() -> None:
    messages = [{"role": "user", "content": "hi"}]
    with (
        OpenAICompatibleServer(token="from-alpha", required_token=SECRET) as alpha,
        OpenAICompatibleServer(token="from-beta", required_token=OTHER_SECRET) as beta,
    ):
        alpha_message = complete_chat(
            alpha.base_url,
            "shared-model",
            messages,
            api_key=SECRET,
            temperature=0,
            max_tokens=16,
        )
        beta_message = complete_chat(
            beta.base_url, "shared-model", messages, api_key=OTHER_SECRET
        )
    assert alpha_message["content"] == "from-alpha"
    assert beta_message["content"] == "from-beta"
    assert alpha.requests[-1].authorization == f"Bearer {SECRET}"
    assert beta.requests[-1].authorization == f"Bearer {OTHER_SECRET}"
    alpha_body = alpha.requests[-1].json()
    assert alpha_body["model"] == "shared-model"
    assert alpha_body["temperature"] == 0
    assert alpha_body["max_tokens"] == 16
    assert "top_k" not in alpha_body
    assert "repeat_penalty" not in alpha_body


def test_manual_model_id_is_sent_when_it_was_not_discovered() -> None:
    with OpenAICompatibleServer(
        token="manual-reply", model_ids=["discovered"]
    ) as server:
        message = complete_chat(
            server.base_url, "typed-by-hand", [{"role": "user", "content": "hi"}]
        )
    assert message["content"] == "manual-reply"
    assert server.requests[-1].json()["model"] == "typed-by-hand"
    assert server.requests[-1].authorization is None


def test_unauthenticated_placeholder_is_not_the_openai_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-env-key")
    with OpenAICompatibleServer(token="ok") as server:
        complete_chat(
            server.base_url,
            "shared-model",
            [{"role": "user", "content": "hi"}],
            unauthenticated=True,
        )
    assert server.requests[-1].authorization == f"Bearer {UNAUTHENTICATED_PLACEHOLDER}"
    assert "unrelated-openai-env-key" not in (server.requests[-1].authorization or "")


def test_streaming_joins_deltas_and_stops_at_done() -> None:
    with OpenAICompatibleServer(token="streamed") as server:
        parts = list(
            stream_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
                api_key=None,
            )
        )
    assert "".join(parts) == "streamed"
    assert server.requests[-1].json()["stream"] is True


def test_sse_parser_ignores_malformed_lines() -> None:
    lines = iter(
        [
            "data: {",
            'data: {"choices":[{"delta":{"content":"ab"}}]}',
            "data: [DONE]",
            'data: {"choices":[{"delta":{"content":"hidden"}}]}',
        ]
    )
    assert list(iter_sse_content(lines)) == ["ab"]


def test_tool_call_round_trip() -> None:
    tools = [
        {
            "type": "function",
            "function": {
                "name": "ping",
                "parameters": {
                    "type": "object",
                    "properties": {"value": {"type": "integer"}},
                },
            },
        }
    ]
    with OpenAICompatibleServer(token="unused") as server:
        message = complete_chat(
            server.base_url,
            "shared-model",
            [{"role": "user", "content": "ping"}],
            tools=tools,
        )
    assert message["tool_calls"][0]["function"]["name"] == "ping"
    arguments = json.loads(message["tool_calls"][0]["function"]["arguments"])
    assert arguments == {"value": 1}


def test_chat_errors_do_not_include_the_key() -> None:
    with OpenAICompatibleServer(token="unused", required_token=SECRET) as server:
        with pytest.raises(ValueError, match="Authentication failed") as auth_error:
            complete_chat(
                server.base_url,
                "shared-model",
                [{"role": "user", "content": "hi"}],
                api_key="wrong-key",
            )
    assert "wrong-key" not in str(auth_error.value)
    assert SECRET not in redact_text(str(auth_error.value))

    with pytest.raises(ValueError, match="Could not connect"):
        complete_chat(
            "http://127.0.0.1:1/v1", "shared-model", [{"role": "user", "content": "hi"}]
        )


def test_one_down_server_does_not_block_another() -> None:
    messages = [{"role": "user", "content": "hi"}]
    with OpenAICompatibleServer(token="alive") as alive:
        with pytest.raises(ValueError):
            complete_chat("http://127.0.0.1:1/v1", "shared-model", messages)
        message = complete_chat(alive.base_url, "shared-model", messages)
    assert message["content"] == "alive"
