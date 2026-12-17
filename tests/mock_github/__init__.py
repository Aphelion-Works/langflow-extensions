"""Deterministic GitHub API stand-in for skill-loader tests."""

from mock_github.server import MockGitHub, SHA_NEW, SHA_OLD

__all__ = ["MockGitHub", "SHA_NEW", "SHA_OLD"]
