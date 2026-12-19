from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from lfx_agent_skills.cache import ContentCache
from lfx_agent_skills.config import build_source
from lfx_agent_skills.errors import (
    PathPolicyError,
    SkillParseError,
    SkillsError,
)
from lfx_agent_skills.github_client import FileFetch
from lfx_agent_skills.service import SkillService, run_safely
from mock_github.server import SHA_OLD, MockGitHub

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "examples" / "skills-fixture"


@pytest.fixture
def github_source():
    server = MockGitHub()
    files = {
        path.relative_to(FIXTURE).as_posix(): path.read_bytes()
        for path in FIXTURE.rglob("*")
        if path.is_file()
    }
    repo = server.add_repo("example-org", "agent-skills")
    repo.files[SHA_OLD] = files
    host = server.start()
    source = build_source(
        repository="example-org/agent-skills",
        api_host=host,
        git_ref=SHA_OLD,
        resolver=lambda *_args: [],
    )
    yield server, source
    server.stop()


def test_list_skills_query_limit_and_parse_skip(github_source):
    _server, source = github_source
    service = SkillService(cache=ContentCache())
    with pytest.raises(PathPolicyError):
        service.list_skills(source, "x" * 300)
    broken_source = build_source(
        repository=source.repository,
        api_host=f"{source.endpoint.host}:{source.endpoint.port}",
        git_ref=source.requested_ref,
        max_skills=50,
        refresh=True,
        resolver=lambda *_args: [],
    )
    _server.repos[("example-org", "agent-skills")].files[SHA_OLD][
        "skills/broken/SKILL.md"
    ] = b"---\nname: other\ndescription: Broken skill.\n---\n"
    catalog = service.list_skills(broken_source)
    assert any(item["path"] == "skills/broken/SKILL.md" for item in catalog["skipped"])


def test_get_version_without_skill_and_root_skill_path(github_source):
    _server, source = github_source
    service = SkillService(cache=ContentCache())
    version = service.get_version(source)
    assert version["skill_id"] is None
    root_source = build_source(
        repository=source.repository,
        api_host=f"{source.endpoint.host}:{source.endpoint.port}",
        skills_root="",
        git_ref=SHA_OLD,
        resolver=lambda *_args: [],
    )
    root_source_files = dict(
        _server.repos[("example-org", "agent-skills")].files[SHA_OLD]
    )
    root_source_files["SKILL.md"] = (
        b"---\nname: agent-skills\ndescription: Root skill.\n---\nRoot body.\n"
    )
    _server.repos[("example-org", "agent-skills")].files[SHA_OLD] = root_source_files
    loaded = service.load_skill(root_source, ".")
    assert loaded["path"] == "SKILL.md"


def test_read_reference_rejects_binary_and_run_safely():
    service = SkillService(cache=ContentCache())
    source = build_source(
        repository="example-org/agent-skills", resolver=lambda *_args: []
    )
    client = MagicMock()
    client.resolve_commit.return_value = SHA_OLD
    client.get_tree.return_value = {"tree": [], "truncated": False}
    client.get_file.side_effect = [
        FileFetch(False, b"---\nname: api-design\ndescription: ok\n---\n", None),
        FileFetch(False, b"\xff\xfe", None),
    ]

    def _client_for(_source):
        return client

    service._client = _client_for  # type: ignore[method-assign]
    with pytest.raises(SkillParseError):
        service.read_reference(
            source, "skills/api-design", "references/api-guidelines.md"
        )

    with pytest.raises(ValueError):
        run_safely(lambda: (_ for _ in ()).throw(SkillsError("secret")), ["secret"])
    with pytest.raises(ValueError, match="Skill request failed."):
        run_safely(lambda: (_ for _ in ()).throw(RuntimeError()), [])
