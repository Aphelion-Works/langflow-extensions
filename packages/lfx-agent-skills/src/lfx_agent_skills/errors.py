"""Redacted errors for skill loading.

Messages are safe to show to an operator or a model. They never include
credential material.
"""

from __future__ import annotations


class SkillsError(Exception):
    """Base error. ``code`` is a stable machine-readable identifier."""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.code = code


class ConfigError(SkillsError):
    """Operator configuration failed validation."""


class GitHubError(SkillsError):
    """The GitHub request failed, was refused, or was not attempted."""


class PathPolicyError(SkillsError):
    """A skill or resource path is outside the approved directory."""


class SkillParseError(SkillsError):
    """A SKILL.md document is missing, malformed, or unsafe to parse."""
