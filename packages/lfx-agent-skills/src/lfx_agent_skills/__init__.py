"""Read-only GitHub Agent Skills loader for Langflow.

Importing this package does not import Langflow. Component modules live under
``components`` and are loaded by the Langflow extension loader.
"""

from __future__ import annotations

__version__ = "0.1.0"


def clear_cache(auth_fingerprint: str | None = None) -> int:
    """Drop cached skill bytes and revision pins.

    Pass an authentication fingerprint to clear only that credential's entries.
    The fingerprint is a hash prefix, never the token itself.
    """

    from lfx_agent_skills.cache import clear_cache as _clear_cache

    return _clear_cache(auth_fingerprint)


__all__ = ["__version__", "clear_cache"]
