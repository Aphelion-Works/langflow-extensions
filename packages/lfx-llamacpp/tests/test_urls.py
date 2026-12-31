"""API-root rules for the llama.cpp provider."""

from __future__ import annotations

import pytest
from lfx_llamacpp.urls import (
    ApiRootError,
    chat_completions_url,
    ensure_v1_root,
    models_url,
    normalize_api_root,
)


def test_explicit_v1_root_is_preserved() -> None:
    assert normalize_api_root("http://127.0.0.1:8080/v1") == "http://127.0.0.1:8080/v1"
    assert models_url("http://127.0.0.1:8080/v1/") == "http://127.0.0.1:8080/v1/models"
    assert (
        chat_completions_url("http://127.0.0.1:8080/v1")
        == "http://127.0.0.1:8080/v1/chat/completions"
    )


def test_bare_origin_gains_a_single_v1_segment() -> None:
    assert normalize_api_root("127.0.0.1:9") == "http://127.0.0.1:9"
    assert ensure_v1_root("http://127.0.0.1:9") == "http://127.0.0.1:9/v1"
    assert models_url("http://127.0.0.1:9/") == "http://127.0.0.1:9/v1/models"


def test_gateway_prefix_is_not_stripped() -> None:
    root = "https://gateway.example/team/llama/v1"
    assert models_url(root) == "https://gateway.example/team/llama/v1/models"
    assert "/v1/v1/" not in models_url(root)


def test_scheme_is_lowercased_and_ipv6_host_is_kept() -> None:
    assert normalize_api_root("HTTP://[::1]:8080/v1") == "http://[::1]:8080/v1"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "ftp://127.0.0.1/v1",
        "http://user:secret@127.0.0.1:8080/v1",
        "http://127.0.0.1:8080/v1#fragment",
        "http://127.0.0.1:8080/v1?api_key=hidden",
        "http://127.0.0.1:8080/v1?token=hidden",
        "http://127.0.0.1:8080/v1?unrelated=1",
        "http://127.0.0.1:8080/../v1",
        "http://",
        "file:///tmp/model",
        "http://127.0.0.1:8080/v1\\models",
    ],
)
def test_unsafe_roots_are_rejected(raw: str) -> None:
    with pytest.raises(ApiRootError):
        normalize_api_root(raw)


def test_non_string_roots_are_rejected() -> None:
    with pytest.raises(ApiRootError, match="must be a string"):
        normalize_api_root(None)  # type: ignore[arg-type]
