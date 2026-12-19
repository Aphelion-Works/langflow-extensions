import socket

import pytest
from lfx_agent_skills.config import (
    Endpoint,
    build_source,
    parse_extensions,
    resolve_token,
    validate_api_host,
)
from lfx_agent_skills.errors import ConfigError, PathPolicyError
from lfx_agent_skills.resource_policy import extension_allowed, normalize_root


def test_parse_extensions_and_boolean_int_coercion():
    assert "md" in parse_extensions("md,TXT")
    with pytest.raises(ConfigError):
        parse_extensions(",,,")
    with pytest.raises(ConfigError):
        parse_extensions("a" * 9)
    source = build_source(
        repository="example-org/agent-skills",
        timeout_seconds="12",
        ttl_seconds="0",
        refresh="yes",
        allow_stale="off",
        invalidate_cache="1",
        max_resource_bytes="2048",
        max_skills="3",
        resolver=lambda *_args: [],
    )
    assert source.timeout_seconds == 12.0
    assert source.ttl_seconds == 0
    assert source.refresh is True
    assert source.allow_stale is False
    assert source.invalidate_cache is True
    assert source.max_resource_bytes == 2048
    assert source.max_skills == 3
    with pytest.raises(ConfigError):
        build_source(
            repository="example-org/agent-skills",
            timeout_seconds="abc",
            resolver=lambda *_args: [],
        )


def test_validate_api_host_ports_and_resolution():
    with pytest.raises(ConfigError):
        validate_api_host("github.example.com:abc", resolver=lambda *_args: [])
    with pytest.raises(ConfigError):
        validate_api_host(":::1")

    def _gaierror(*_args):
        raise socket.gaierror("missing")

    with pytest.raises(ConfigError):
        validate_api_host("missing.example", resolver=_gaierror)
    with pytest.raises(ConfigError):
        validate_api_host("missing.example", resolver=lambda *_args: [])
    endpoint = validate_api_host(
        "gitlab.example.com",
        resolver=lambda *_args: [(None, None, None, None, ("8.8.8.8", 0))],
    )
    assert endpoint == Endpoint(host="gitlab.example.com", port=443, https=True)


def test_resolve_token_env_and_validation(monkeypatch):
    monkeypatch.setenv("SKILLS_TOKEN", "read-token-123456")
    assert (
        resolve_token(auth_mode="token", token_value=None, token_env_var="SKILLS_TOKEN")
        == "read-token-123456"
    )
    with pytest.raises(ConfigError):
        resolve_token(auth_mode="token", token_value=None, token_env_var="bad name")
    with pytest.raises(ConfigError):
        resolve_token(
            auth_mode="oauth", token_value="read-token-123456", token_env_var=None
        )
    monkeypatch.delenv("SKILLS_TOKEN", raising=False)
    with pytest.raises(ConfigError):
        resolve_token(auth_mode="token", token_value=None, token_env_var="SKILLS_TOKEN")
    with pytest.raises(ConfigError):
        resolve_token(auth_mode="token", token_value="short", token_env_var=None)
    assert (
        resolve_token(
            auth_mode="public", token_value="read-token-123456", token_env_var=None
        )
        is None
    )


def test_normalize_root_and_extension_policy():
    assert normalize_root(None) == ""
    assert normalize_root(".") == ""
    with pytest.raises(ConfigError):
        build_source(
            repository="example-org/agent-skills",
            github_token=object(),
            auth_mode="token",
            resolver=lambda *_args: [],
        )
    extension_allowed("skills/a/readme.md", frozenset({"md"}))
    with pytest.raises(PathPolicyError):
        extension_allowed("skills/a/run.py", frozenset({"md"}))
