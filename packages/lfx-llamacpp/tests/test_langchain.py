"""The registered provider talks to llama.cpp through ChatOpenAI."""

from __future__ import annotations

import pytest
from lfx.base.models.provider_registry import clear
from lfx.base.models.unified_models.instantiation import get_llm
from lfx.extension.loader import load_extension
from lfx_llamacpp.discovery import API_KEY_VARIABLE, BASE_URL_VARIABLE
from openai_server import OpenAICompatibleServer

PACKAGE_DIR = __import__("pathlib").Path(__file__).resolve().parents[1]
MANIFEST_DIR = PACKAGE_DIR / "src" / "lfx_llamacpp"
SECRET = "llamacpp-test-key"


@pytest.fixture(autouse=True)
def _registry():
    clear()
    yield
    clear()


def _selection(name: str) -> list[dict[str, object]]:
    # get_llm accepts a one-item list. A bare dict is rejected as "no selection".
    return [{"name": name, "provider": "llama.cpp", "metadata": {}}]


def test_get_llm_uses_provider_url_and_ignores_openai_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-env-key")
    monkeypatch.delenv(API_KEY_VARIABLE, raising=False)
    load_extension(MANIFEST_DIR)
    with OpenAICompatibleServer(
        token="from-llamacpp", model_ids=["shared-model"]
    ) as server:
        monkeypatch.setenv(BASE_URL_VARIABLE, server.base_url)
        llm = get_llm(
            _selection("shared-model"), user_id=None, temperature=0, max_tokens=8
        )
        reply = llm.invoke("hi")
    assert "from-llamacpp" in reply.content
    chat = next(
        request for request in server.requests if request.path == "/v1/chat/completions"
    )
    assert chat.authorization == "Bearer EMPTY"
    assert "unrelated-openai-env-key" not in (chat.authorization or "")
    assert chat.json()["model"] == "shared-model"


def test_get_llm_sends_the_provider_key_and_streams(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-openai-env-key")
    monkeypatch.setenv(API_KEY_VARIABLE, SECRET)
    monkeypatch.delenv("LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", raising=False)
    load_extension(MANIFEST_DIR)
    with OpenAICompatibleServer(
        token="streamed", required_token=SECRET, model_ids=["manual-id"]
    ) as server:
        monkeypatch.setenv(BASE_URL_VARIABLE, server.base_url)
        with pytest.raises(ValueError, match="Refusing to send") as blocked:
            get_llm(_selection("manual-id"), user_id=None, stream=True)
        assert SECRET not in str(blocked.value)
        assert "unrelated-openai-env-key" not in str(blocked.value)
        # An environment-sourced key is an operator credential. lfx sends it to a
        # non-default http host only when that host is explicitly allowlisted.
        monkeypatch.setenv(
            "LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS", "http://127.0.0.1"
        )
        llm = get_llm(_selection("manual-id"), user_id=None, stream=True)
        chunks = list(llm.stream("hi"))
    text = "".join(chunk.content for chunk in chunks if getattr(chunk, "content", None))
    assert text == "streamed"
    chat = next(
        request for request in server.requests if request.path == "/v1/chat/completions"
    )
    assert chat.authorization == f"Bearer {SECRET}"
    assert "unrelated-openai-env-key" not in (chat.authorization or "")
    assert chat.json()["model"] == "manual-id"
    assert chat.json()["stream"] is True


def test_get_llm_tool_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(API_KEY_VARIABLE, raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    load_extension(MANIFEST_DIR)
    with OpenAICompatibleServer(token="unused") as server:
        monkeypatch.setenv(BASE_URL_VARIABLE, server.base_url)
        llm = get_llm(_selection("shared-model"), user_id=None)
        bound = llm.bind_tools(
            [
                {
                    "type": "function",
                    "function": {
                        "name": "ping",
                        "description": "Return a number.",
                        "parameters": {
                            "type": "object",
                            "properties": {"value": {"type": "integer"}},
                        },
                    },
                }
            ]
        )
        reply = bound.invoke("ping")
    tool_calls = getattr(reply, "tool_calls", None) or []
    assert tool_calls
    assert tool_calls[0]["name"] == "ping"
