"""Parse an OpenAI-compatible ``/v1/models`` body.

Model ids are kept exactly as the server sent them, including slashes.
Duplicate ids keep the first occurrence. Rows without a string id are skipped.
"""

from __future__ import annotations

MAX_MODELS = 500


def parse_model_ids(payload: object) -> list[str]:
    """Return model ids from ``{"data": [...]}`` or a plain list.

    Malformed bodies return an empty list instead of raising, so a bad models
    response cannot crash provider discovery.
    """
    rows = _rows(payload)
    if rows is None:
        return []

    seen: set[str] = set()
    model_ids: list[str] = []
    for row in rows:
        model_id = _model_id(row)
        if model_id is None or model_id in seen:
            continue
        seen.add(model_id)
        model_ids.append(model_id)
        if len(model_ids) >= MAX_MODELS:
            break
    return model_ids


def _rows(payload: object) -> list[object] | None:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, list):
            return data
    return None


def _model_id(row: object) -> str | None:
    if isinstance(row, str):
        return row or None
    if isinstance(row, dict):
        model_id = row.get("id")
        if isinstance(model_id, str) and model_id:
            return model_id
    return None
