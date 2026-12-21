"""Extra redaction on top of langflow_sdk.normalize_flow."""

from __future__ import annotations

import copy
from typing import Any

from langflow_sdk.serialization import normalize_flow

_SECRET_FIELD_NAMES = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "secret",
        "token",
    }
)
_DROP_TOP_LEVEL = frozenset(
    {
        "chat_history",
        "last_session",
        "memory",
        "messages",
        "session_id",
    }
)


def normalize_agent_flow(flow: dict[str, Any]) -> dict[str, Any]:
    """Return a Git-safe flow document."""
    cleaned = normalize_flow(
        flow,
        strip_volatile=True,
        strip_secrets=True,
        sort_keys=True,
        code_as_lines=True,
        strip_node_volatile=True,
    )
    return _drop_disallowed(copy.deepcopy(cleaned))


def assert_no_secret_keys(payload: object, *, path: str = "") -> None:
    """Raise ValueError if a forbidden key appears anywhere."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            joined = f"{path}.{key}" if path else key
            if key.casefold() in _SECRET_FIELD_NAMES:
                raise ValueError(f"Export contains a forbidden key: {joined}")
            assert_no_secret_keys(value, path=joined)
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            assert_no_secret_keys(item, path=f"{path}[{index}]")


def _drop_disallowed(payload: dict[str, Any]) -> dict[str, Any]:
    for key in _DROP_TOP_LEVEL:
        payload.pop(key, None)
    return payload
