"""Langflow extension settings screen registration."""

from __future__ import annotations


def collect_screens() -> list[dict[str, object]]:
    return [
        {
            "id": "agent-backups",
            "title": "Agent backups",
            "icon": "GitBranch",
            "kind": "native",
            "order": 48,
        },
    ]
