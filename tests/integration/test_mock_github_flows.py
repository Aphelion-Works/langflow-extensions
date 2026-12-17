"""Mock GitHub flows for catalog, pinning, isolation, and failure handling."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lfx_agent_skills.cache import GLOBAL_CACHE
from lfx_agent_skills.config import build_source, export_configuration
from lfx_agent_skills.errors import GitHubError, PathPolicyError, SkillsError
from lfx_agent_skills.github_client import GitHubClient
from lfx_agent_skills.service import SkillService
from mock_github.server import SHA_NEW, SHA_OLD, MockGitHub

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "skills-fixture"
TOKEN = "token-alpha"
OTHER_TOKEN = "token-beta"
PRIVATE_MARKER = b"PRIVATE_SKILL_BODY_MARKER"


@pytest.fixture
def github():
    server = MockGitHub()
    files = {
        path.relative_to(FIXTURE).as_posix(): path.read_bytes()
        for path in FIXTURE.rglob("*")
        if path.is_file()
    }
    repo = server.add_repo("example-org", "agent-skills")
    repo.files[SHA_OLD] = files
    updated = dict(files)
    updated["skills/api-design/SKILL.md"] = (
        b"---\nname: api-design\ndescription: Design and review APIs using the team's approved guidelines.\n"
        b"---\nVersion two of the approved guidelines.\n"
    )
    repo.files[SHA_NEW] = updated
    repo.extra_entries = [
        {"path": "skills/api-design/escape-link", "mode": "120000", "type": "blob", "sha": "e" * 40, "size": 4},
        {"path": "skills/vendor", "mode": "160000", "type": "commit", "sha": "f" * 40},
    ]
    repo.symlink_paths.add("skills/api-design/escape-link")
    repo.submodule_paths.add("skills/vendor")
    private = server.add_repo("example-org", "private-skills", private=True, token=TOKEN)
    private.files[SHA_OLD] = {
        "skills/private-skill/SKILL.md": (
            b"---\nname: private-skill\ndescription: Private catalog entry.\n---\n" + PRIVATE_MARKER + b"\n"
        )
    }
    other = server.add_repo("example-org", "other-skills", private=True, token=OTHER_TOKEN)
    other.files[SHA_OLD] = {
        "skills/other-skill/SKILL.md": (
            b"---\nname: other-skill\ndescription: Second repository skill.\n---\nOther repository body.\n"
        )
    }
    host = server.start()
    yield server, host
    server.stop()


def _source(host: str, **overrides):
    values = {
        "repository": "example-org/agent-skills",
        "git_ref": "main",
        "skills_root": "skills",
        "auth_mode": "public",
        "api_host": host,
        "ttl_seconds": 300,
    }
    values.update(overrides)
    return build_source(**values)


def test_catalog_load_reference_and_fixed_prompt(github):
    server, host = github
    service = SkillService()
    source = _source(host)
    catalog = service.list_skills(source, query="approved guidelines")
    assert catalog["resolved_commit"] == SHA_OLD
    assert catalog["truncated"] is False
    assert catalog["complete"] is True
    ids = {skill["id"] for skill in catalog["skills"]}
    assert ids == {"skills/api-design"}
    full = service.list_skills(source, query=None)
    names = [skill["name"] for skill in full["skills"]]
    assert names.count("api-design") == 2
    assert "api-design" in full["duplicate_names"]
    assert all(not skill["path"].startswith("secrets/") for skill in full["skills"])
    skipped = {item["path"] for item in full["skipped"]}
    assert "skills/broken-skill/SKILL.md" in skipped
    assert "skills/unsafe-skill/SKILL.md" in skipped
    loaded = service.load_skill(source, "skills/api-design")
    assert loaded["resolved_commit"] == SHA_OLD
    assert loaded["allowed_tools_enforced"] is False
    assert "Bash" not in loaded["instructions"]
    reference = service.read_reference(source, "skills/api-design", "references/api-guidelines.md")
    assert reference["resolved_commit"] == SHA_OLD
    assert reference["executable"] is False
    assert "resource names" in reference["text"]
    prompt = (
        "Apply the following approved skill to the task, within the agent's existing "
        "instructions, permissions and tool restrictions.\n\nSkill instructions:\n"
        f"{loaded['instructions']}\n\nUser task:\nDesign a webhook\n"
    )
    assert "approved guidelines" in prompt
    assert "Design a webhook" in prompt
    assert set(server.methods()) == {"GET"}


def test_branch_move_keeps_the_resolved_commit_until_refresh(github):
    server, host = github
    service = SkillService()
    first = service.load_skill(_source(host), "skills/api-design")
    assert first["resolved_commit"] == SHA_OLD
    assert "Version two" not in first["instructions"]
    server.repos[("example-org", "agent-skills")].branches["main"] = SHA_NEW
    before = len(server.log)
    second = service.load_skill(_source(host), "skills/api-design")
    assert second["resolved_commit"] == SHA_OLD
    assert "Version two" not in second["instructions"]
    assert all(SHA_NEW not in entry["path"] and SHA_NEW not in entry["query"] for entry in server.log[before:])
    refreshed = service.load_skill(_source(host, refresh=True), "skills/api-design")
    assert refreshed["resolved_commit"] == SHA_NEW
    assert "Version two" in refreshed["instructions"]
    reference = service.read_reference(_source(host), "skills/api-design", "references/api-guidelines.md")
    assert reference["resolved_commit"] == SHA_NEW


def test_two_repositories_do_not_share_private_cache(github):
    _server, host = github
    service = SkillService()
    private = service.load_skill(
        _source(host, repository="example-org/private-skills", auth_mode="token", github_token=TOKEN),
        "skills/private-skill",
    )
    other = service.load_skill(
        _source(host, repository="example-org/other-skills", auth_mode="token", github_token=OTHER_TOKEN),
        "skills/other-skill",
    )
    assert PRIVATE_MARKER.decode() in private["instructions"]
    assert PRIVATE_MARKER.decode() not in other["instructions"]
    assert other["repository"] == "example-org/other-skills"
    with pytest.raises(SkillsError):
        service.load_skill(
            _source(host, repository="example-org/private-skills", auth_mode="public"),
            "skills/private-skill",
        )
    with pytest.raises(SkillsError):
        service.load_skill(
            _source(host, repository="example-org/private-skills", auth_mode="token", github_token="wrong-token-value"),
            "skills/private-skill",
        )


def test_public_requests_omit_authorization_and_errors_are_redacted(github):
    server, host = github
    service = SkillService()
    service.list_skills(_source(host, github_token=TOKEN, auth_mode="public"))
    assert all(entry["authorization"] == "" for entry in server.log)
    server.force_status = 401
    try:
        service.get_version(_source(host, refresh=True, github_token=TOKEN, auth_mode="token"))
    except GitHubError as exc:
        assert TOKEN not in str(exc)
        assert exc.code == "unauthorized"
    else:
        raise AssertionError("authentication failure was not reported")


def test_rate_limit_redirect_timeout_and_path_scope(github):
    server, host = github
    service = SkillService()
    service.list_skills(_source(host))
    observed = len(server.log)
    server.force_status = 429
    with pytest.raises(GitHubError) as rate:
        service.get_version(_source(host, refresh=True))
    assert rate.value.code == "rate-limit"
    assert len(server.log) == observed + 1
    server.force_status = 302
    with pytest.raises(GitHubError) as redirect:
        service.get_version(_source(host, refresh=True, git_ref=SHA_OLD))
    assert redirect.value.code == "redirect"
    assert "evil.example" not in str(redirect.value)
    assert "token-alpha" not in str(redirect.value)
    server.force_status = None
    server.delay_seconds = 1.2
    with pytest.raises(GitHubError) as timeout:
        service.get_version(_source(host, refresh=True, git_ref=SHA_OLD, timeout_seconds=1))
    assert timeout.value.code == "timeout"
    server.delay_seconds = 0
    with pytest.raises(PathPolicyError):
        service.read_reference(_source(host), "skills/api-design", "scripts/should-not-run.py")
    with pytest.raises(SkillsError):
        service.read_reference(_source(host), "skills/api-design", "escape-link")
    assert set(server.methods()) == {"GET"}


def test_stale_mode_reports_the_same_commit_and_does_not_substitute(github):
    server, host = github
    service = SkillService()
    original = service.load_skill(_source(host), "skills/api-design")
    for entry in GLOBAL_CACHE._entries.values():
        entry.stored_at -= 10_000
    server.repos[("example-org", "agent-skills")].branches["main"] = SHA_NEW
    server.force_status = 500
    stale = service.load_skill(_source(host, allow_stale=True), "skills/api-design")
    assert stale["resolved_commit"] == SHA_OLD
    assert stale["freshness"]["stale"] is True
    assert stale["freshness"]["unverified"] is True
    assert "Version two" not in stale["instructions"]
    with pytest.raises(GitHubError):
        service.load_skill(_source(host, allow_stale=False, refresh=True), "skills/api-design")


def test_truncated_tree_is_not_reported_as_complete(github):
    server, host = github
    server.repos[("example-org", "agent-skills")].truncated = True
    catalog = SkillService().list_skills(_source(host, refresh=True))
    assert catalog["truncated"] is True
    assert catalog["complete"] is False


def test_export_and_dynamic_selection_use_one_commit(github):
    _server, host = github
    service = SkillService()
    source = _source(host, git_ref=SHA_OLD)
    catalog = service.list_skills(source, "correctness")
    assert [skill["id"] for skill in catalog["skills"]] == ["skills/code-review"]
    chosen = catalog["skills"][0]
    loaded = service.load_skill(source, str(chosen["id"]))
    reference = service.read_reference(source, str(chosen["id"]), "references/checklist.md")
    version = service.get_version(source, str(chosen["id"]))
    assert loaded["resolved_commit"] == reference["resolved_commit"] == version["resolved_commit"] == SHA_OLD
    exported = export_configuration(
        {
            "repository": source.repository,
            "git_ref": SHA_OLD,
            "skills_root": "skills",
            "auth_mode": "token",
            "token_env_var": "GITHUB_SKILLS_TOKEN",
            "github_token": TOKEN,
            "skill_id": chosen["id"],
        }
    )
    encoded = json.dumps(exported)
    assert TOKEN not in encoded
    assert PRIVATE_MARKER.decode() not in encoded
    assert exported["git_ref"] == SHA_OLD
    assert exported["github_token"] == ""


def test_client_has_no_write_method():
    assert not any(hasattr(GitHubClient, name) for name in ("post", "put", "patch", "delete"))
