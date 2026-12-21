"""Shared fixtures for agent backup tests."""

from __future__ import annotations

import subprocess  # nosec B404
from pathlib import Path
from uuid import UUID

import pytest
from langflow_sdk.models import Flow


@pytest.fixture
def flow_id() -> UUID:
    return UUID("11111111-1111-4111-8111-111111111111")


@pytest.fixture
def sample_flow(flow_id: UUID) -> Flow:
    return Flow(
        id=flow_id,
        name="My Agent Flow",
        data={"nodes": [], "edges": []},
    )


def init_git_repo(path: Path) -> None:
    subprocess.run(["git", "init", "-b", "main", "-q"], cwd=path, check=True)  # nosec B603,B607
    subprocess.run(  # nosec B603,B607
        ["git", "config", "user.email", "backup@example.com"],
        cwd=path,
        check=True,
    )
    subprocess.run(["git", "config", "user.name", "backup"], cwd=path, check=True)  # nosec B603,B607
