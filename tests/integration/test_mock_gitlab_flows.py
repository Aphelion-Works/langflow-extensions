"""GitLab host flows against loopback API v4."""

from __future__ import annotations

from pathlib import Path

import pytest

from lfx_agent_skills.config import build_source
from lfx_agent_skills.service import SkillService
from mock_github.server import SHA_OLD
from mock_gitlab.server import MockGitLab

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "skills-fixture"


@pytest.fixture
def gitlab():
    server = MockGitLab()
    files = {
        path.relative_to(FIXTURE).as_posix(): path.read_bytes()
        for path in FIXTURE.rglob("*")
        if path.is_file()
    }
    repo = server.add_repo("example-org", "agent-skills")
    repo.files[SHA_OLD] = files
    host = server.start()
    yield server, host
    server.stop()


def _source(host: str, **overrides):
    values = {
        "git_host": "gitlab",
        "repository": "example-org/agent-skills",
        "git_ref": "main",
        "skills_root": "skills",
        "auth_mode": "public",
        "api_host": host,
        "ttl_seconds": 300,
    }
    values.update(overrides)
    return build_source(**values)


def test_gitlab_catalog_and_load(gitlab):
    _server, host = gitlab
    service = SkillService()
    source = _source(host)
    catalog = service.list_skills(source, query="approved guidelines")
    assert catalog["resolved_commit"] == SHA_OLD
    assert catalog["skills"]
    loaded = service.load_skill(source, "skills/api-design")
    assert loaded["resolved_commit"] == SHA_OLD
    assert "approved" in loaded["instructions"].lower()