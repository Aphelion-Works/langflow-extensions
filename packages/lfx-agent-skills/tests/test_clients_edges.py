from __future__ import annotations

from pathlib import Path

import pytest
from lfx_agent_skills.config import validate_api_host
from lfx_agent_skills.errors import GitHubError
from lfx_agent_skills.github_client import (
    GitHubClient,
    _rate_limited,
    _read_limited,
    _safe_message,
)
from lfx_agent_skills.gitlab_client import GitLabClient
from mock_github.server import SHA_OLD, MockGitHub

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def github_server():
    server = MockGitHub()
    repo = server.add_repo("example-org", "agent-skills")
    repo.files[SHA_OLD] = {"skills/a/SKILL.md": b"---\nname: a\ndescription: ok\n---\n"}
    host = server.start()
    yield server, host, repo
    server.stop()


def test_github_client_repr_commit_tree_and_file_errors(github_server):
    server, host, repo = github_server
    endpoint = validate_api_host(host)
    client = GitHubClient(endpoint, None, timeout=5)
    assert "public" in repr(client)
    assert client.resolve_commit("example-org", "agent-skills", "main") == SHA_OLD
    tree = client.get_tree("example-org", "agent-skills", SHA_OLD)
    assert isinstance(tree["tree"], list)
    body = client.get_file(
        "example-org",
        "agent-skills",
        SHA_OLD,
        "skills/a/SKILL.md",
        etag=None,
        max_bytes=4096,
    )
    assert b"name: a" in body.body
    with pytest.raises(GitHubError) as exc:
        GitHubClient(endpoint, None, timeout=5)._get_json("/outside")
    assert exc.value.code == "invalid-request"
    invalid = GitHubClient(endpoint, None, timeout=5)
    invalid._request = lambda *_args, **_kwargs: (  # type: ignore[method-assign]
        200,
        {},
        b'{"type":"file","encoding":"base64","content":"%%%","size":3}',
    )
    with pytest.raises(GitHubError) as exc:
        invalid.get_file(
            "example-org",
            "agent-skills",
            SHA_OLD,
            "skills/a/SKILL.md",
            etag=None,
            max_bytes=4096,
        )
    assert exc.value.code == "invalid-content"
    server.force_status = 403
    with pytest.raises(GitHubError) as exc:
        client.resolve_commit("example-org", "agent-skills", "main")
    assert exc.value.code == "forbidden"
    server.force_status = 500
    with pytest.raises(GitHubError) as exc:
        client.resolve_commit("example-org", "agent-skills", "main")
    assert exc.value.code == "github-error"
    assert _rate_limited(403, {"x-ratelimit-remaining": "0"}, "") is True
    assert "super-secret-token" not in _safe_message(
        b'{"message":"bad super-secret-token leaked"}', "super-secret-token"
    )


@pytest.fixture
def gitlab_server():
    from mock_gitlab.server import MockGitLab

    server = MockGitLab()
    repo = server.add_repo("example-org", "agent-skills")
    fixture = ROOT / "examples" / "skills-fixture"
    repo.files[SHA_OLD] = {
        path.relative_to(fixture).as_posix(): path.read_bytes()
        for path in fixture.rglob("*")
        if path.is_file()
    }
    host = server.start()
    yield server, host, repo
    server.stop()


def test_gitlab_client_tree_file_and_errors(gitlab_server):
    server, host, repo = gitlab_server
    endpoint = validate_api_host(host)
    client = GitLabClient(endpoint, None, timeout=5)
    assert "public" in repr(client)
    commit = client.resolve_commit("example-org", "agent-skills", "main")
    assert commit == SHA_OLD
    tree = client.get_tree("example-org", "agent-skills", commit)
    assert tree["tree"]
    data = client.get_file(
        "example-org",
        "agent-skills",
        commit,
        "skills/api-design/SKILL.md",
        etag=None,
        max_bytes=200_000,
    )
    assert b"api-design" in data.body
    server.repos[("example-org", "agent-skills")].private = True
    server.repos[("example-org", "agent-skills")].token = "read-token-123456"
    fresh = GitLabClient(endpoint, "wrong-token-value", timeout=5)
    with pytest.raises(GitHubError) as exc:
        fresh.resolve_commit("example-org", "agent-skills", "main")
    assert exc.value.code == "unauthorized"
    public_client = GitLabClient(endpoint, None, timeout=5)
    with pytest.raises(GitHubError) as exc:
        public_client.resolve_commit("example-org", "agent-skills", "main")
    assert exc.value.code == "unauthorized"
    with pytest.raises(GitHubError) as exc:
        GitLabClient(endpoint, None, timeout=5)._request(
            "/api/v4/outside", accept="application/json", etag=None, max_bytes=1024
        )
    assert exc.value.code == "invalid-request"


def test_read_limited_raises_on_oversized_response():
    class _Response:
        def __init__(self):
            self.chunks = [b"x" * 3, b"y"]

        def read(self, size):
            if not self.chunks:
                return b""
            return self.chunks.pop(0)

        def close(self):
            return None

    with pytest.raises(GitHubError) as exc:
        _read_limited(_Response(), max_bytes=2)
    assert exc.value.code == "too-large"
