import pytest
from lfx_agent_skills.config import (
    DEFAULT_GITLAB_API_HOST,
    build_source,
    export_configuration,
    parse_git_host,
    parse_git_ref,
    parse_repository,
    validate_api_host,
)
from lfx_agent_skills.errors import ConfigError, PathPolicyError
from lfx_agent_skills.resource_policy import normalize_skill_id, resolve_resource_path


@pytest.mark.parametrize(
    "value",
    [
        "../secret.md",
        "%2e%2e/secret.md",
        "..%2fsecret.md",
        "/etc/passwd",
        "references/../../outside.md",
        "a\\b",
        "a\x00b",
    ],
)
def test_resource_paths_reject_traversal(value):
    with pytest.raises(PathPolicyError):
        resolve_resource_path("skills/api-design", value, "skills")


def test_skill_id_must_stay_inside_the_configured_root():
    assert normalize_skill_id("skills/api-design", "skills") == "skills/api-design"
    with pytest.raises(PathPolicyError):
        normalize_skill_id("secrets/outside", "skills")
    with pytest.raises(PathPolicyError):
        normalize_skill_id("skills/../secrets", "skills")
    resolved = resolve_resource_path(
        "skills/api-design", "references/api-guidelines.md", "skills"
    )
    assert resolved == "skills/api-design/references/api-guidelines.md"


def test_repository_and_ref_validation():
    assert parse_repository("example-org/agent-skills") == (
        "example-org",
        "agent-skills",
    )
    for bad in ["https://github.com/a/b", "a/b/c", "a", "owner/../../etc", ""]:
        with pytest.raises(ConfigError):
            parse_repository(bad)
    assert parse_git_ref("feature/reviewed") == "feature/reviewed"
    for bad in [
        "../main",
        "main lock",
        "https://example",
        "@{evil}",
        "/refs/heads/main",
    ]:
        with pytest.raises(ConfigError):
            parse_git_ref(bad)


def test_host_policy_blocks_private_addresses_and_allows_loopback():
    def private(_host, _port):
        return [(None, None, None, None, ("169.254.169.254", 0))]

    def public(_host, _port):
        return [(None, None, None, None, ("1.1.1.1", 0))]

    with pytest.raises(ConfigError):
        validate_api_host("github.internal.example", resolver=private)
    with pytest.raises(ConfigError):
        validate_api_host("https://api.github.com/repos")
    endpoint = validate_api_host("github.example.com", resolver=public)
    assert endpoint.https is True
    assert endpoint.port == 443
    local = validate_api_host("127.0.0.1:9")
    assert local.https is False
    assert local.port == 9


def test_git_host_defaults_and_validation():
    assert parse_git_host("github") == "github"
    assert parse_git_host("gitlab") == "gitlab"
    with pytest.raises(ConfigError):
        parse_git_host("bitbucket")
    gitlab_source = build_source(
        repository="example-org/agent-skills",
        git_host="gitlab",
        resolver=lambda *_args: [],
    )
    assert gitlab_source.git_host == "gitlab"
    assert gitlab_source.endpoint.host == DEFAULT_GITLAB_API_HOST


def test_public_mode_drops_tokens_and_export_strips_them():
    source = build_source(
        repository="example-org/agent-skills",
        auth_mode="public",
        github_token="sentinel-token-value",
        api_host="api.github.com",
        resolver=lambda *_args: [],
    )
    assert source.token is None
    exported = export_configuration(
        {
            "repository": "example-org/agent-skills",
            "git_ref": "1111111111111111111111111111111111111111",
            "github_token": "sentinel-token-value",
            "skill_id": "skills/api-design",
        }
    )
    assert exported["github_token"] == ""
    assert "sentinel-token-value" not in str(exported)
    with pytest.raises(ConfigError):
        export_configuration({"repository": "sentinel-token-value/repo"})
