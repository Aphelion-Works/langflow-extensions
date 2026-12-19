import json

import pytest
from lfx_agent_skills.config import validate_api_host
from lfx_agent_skills.errors import GitHubError
from lfx_agent_skills.gitlab_client import GitLabClient


def _client():
    endpoint = validate_api_host("127.0.0.1:9")
    return GitLabClient(endpoint, None, timeout=0.2)


def test_resolve_commit_rejects_invalid_sha():
    client = _client()
    client._get_json = lambda *_args, **_kwargs: {"id": "not-a-sha"}  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client.resolve_commit("org", "repo", "main")
    assert exc.value.code == "invalid-commit"


def test_get_tree_requires_list_payload():
    client = _client()
    client._get_json = lambda *_args, **_kwargs: {"tree": []}  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client.get_tree("org", "repo", "a" * 40)
    assert exc.value.code == "invalid-tree"


def test_get_file_handles_not_modified_and_size_limit():
    client = _client()
    client._request = lambda *_args, **_kwargs: (304, {"etag": "v1"}, b"")  # type: ignore[method-assign]
    result = client.get_file(
        "org", "repo", "a" * 40, "skills/a/SKILL.md", etag="v1", max_bytes=10
    )
    assert result.not_modified is True
    client._request = lambda *_args, **_kwargs: (200, {}, b"x" * 20)  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client.get_file(
            "org", "repo", "a" * 40, "skills/a/SKILL.md", etag=None, max_bytes=10
        )
    assert exc.value.code == "too-large"


def test_get_json_and_raise_for_status_paths():
    client = _client()
    client._request = lambda *_args, **_kwargs: (200, {}, b"not-json")  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client._get_json("/api/v4/projects/org%2Frepo/repository/tree")
    assert exc.value.code == "invalid-response"
    client._request = lambda *_args, **_kwargs: (  # type: ignore[method-assign]
        403,
        {},
        json.dumps({"message": "rate limit exceeded"}).encode(),
    )
    with pytest.raises(GitHubError) as exc:
        client._raise_for_status(
            403, {}, json.dumps({"message": "rate limit exceeded"}).encode()
        )
    assert exc.value.code == "rate-limit"
    with pytest.raises(GitHubError) as exc:
        client._raise_for_status(404, {}, b"{}")
    assert exc.value.code == "not-found"


def test_request_maps_network_failures(monkeypatch):
    client = _client()

    def _boom(*_args, **_kwargs):
        raise TimeoutError()

    monkeypatch.setattr(
        "lfx_agent_skills.gitlab_client.http.client.HTTPConnection.request", _boom
    )
    with pytest.raises(GitHubError) as exc:
        client._request(
            "/api/v4/projects/org%2Frepo/repository/tree",
            accept="application/json",
            etag=None,
            max_bytes=1024,
        )
    assert exc.value.code == "timeout"
