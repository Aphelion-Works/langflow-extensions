"""Extension settings screen registration."""

from __future__ import annotations

from lfx_agent_backups.screens import collect_screens


def test_collect_screens_registers_native_agent_backups() -> None:
    screens = collect_screens()
    assert len(screens) == 1
    screen = screens[0]
    assert screen["id"] == "agent-backups"
    assert screen["kind"] == "native"
