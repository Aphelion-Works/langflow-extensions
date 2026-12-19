import pytest
from lfx_agent_skills.config import validate_api_host
from lfx_agent_skills.errors import GitHubError
from lfx_agent_skills.github_client import GitHubClient


def _client():
    return GitHubClient(validate_api_host("127.0.0.1:9"), None, timeout=0.2)


def test_resolve_commit_and_tree_validation():
    client = _client()
    client._get_json = lambda *_args, **_kwargs: {"sha": "short"}  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client.resolve_commit("org", "repo", "main")
    assert exc.value.code == "invalid-commit"
    client._get_json = lambda *_args, **_kwargs: {"tree": "bad"}  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client.get_tree("org", "repo", "a" * 40)
    assert exc.value.code == "invalid-tree"


def test_get_file_rejects_symlink_submodule_and_non_file_payloads():
    client = _client()

    def _payload(payload):
        client._request = lambda *_args, **_kwargs: (  # type: ignore[method-assign]
            200,
            {},
            __import__("json").dumps(payload).encode(),
        )

    _payload({"type": "symlink"})
    with pytest.raises(GitHubError) as exc:
        client.get_file("org", "repo", "a" * 40, "path", etag=None, max_bytes=100)
    assert exc.value.code == "symlink"
    _payload({"type": "submodule"})
    with pytest.raises(GitHubError) as exc:
        client.get_file("org", "repo", "a" * 40, "path", etag=None, max_bytes=100)
    assert exc.value.code == "submodule"
    _payload({"type": "dir"})
    with pytest.raises(GitHubError) as exc:
        client.get_file("org", "repo", "a" * 40, "path", etag=None, max_bytes=100)
    assert exc.value.code == "not-a-file"
    _payload({"type": "file", "encoding": "none", "content": "x", "size": 1})
    with pytest.raises(GitHubError) as exc:
        client.get_file("org", "repo", "a" * 40, "path", etag=None, max_bytes=100)
    assert exc.value.code == "not-inline"


def test_not_modified_and_forbidden_paths():
    client = _client()
    client._request = lambda *_args, **_kwargs: (304, {"etag": "v"}, b"")  # type: ignore[method-assign]
    result = client.get_file("org", "repo", "a" * 40, "path", etag="v", max_bytes=100)
    assert result.not_modified is True
    client._request = lambda *_args, **_kwargs: (403, {}, b'{"message":"nope"}')  # type: ignore[method-assign]
    with pytest.raises(GitHubError) as exc:
        client._raise_for_status(403, {}, b'{"message":"nope"}')
    assert exc.value.code == "forbidden"
