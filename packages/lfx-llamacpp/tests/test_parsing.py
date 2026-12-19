"""Model-list parsing."""

from __future__ import annotations

from lfx_llamacpp.parsing import MAX_MODELS, parse_model_ids


def test_preserves_exact_ids_order_and_slashes() -> None:
    payload = {
        "data": [
            {"id": "shared-model"},
            {"id": "org/model"},
            {"id": "shared-model"},
            {"id": ""},
            {"name": "missing-id"},
            None,
            {"id": 3},
        ]
    }
    assert parse_model_ids(payload) == ["shared-model", "org/model"]


def test_plain_list_of_strings() -> None:
    assert parse_model_ids(["b", "a", "b"]) == ["b", "a"]


def test_malformed_and_empty_bodies() -> None:
    assert parse_model_ids({"data": "nope"}) == []
    assert parse_model_ids({"object": "list"}) == []
    assert parse_model_ids(None) == []
    assert parse_model_ids({"data": []}) == []


def test_model_list_is_capped() -> None:
    payload = {"data": [{"id": f"model-{index}"} for index in range(MAX_MODELS + 25)]}
    assert len(parse_model_ids(payload)) == MAX_MODELS
    assert parse_model_ids(payload)[0] == "model-0"
