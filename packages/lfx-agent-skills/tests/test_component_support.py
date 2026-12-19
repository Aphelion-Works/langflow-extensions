from __future__ import annotations

import pytest
from lfx_agent_skills.component_forge import ForgeHostComponentMixin
from lfx_agent_skills.component_support import (
    configuration_for_export,
    execute,
    operator_inputs,
    provenance_status,
    source_from_component,
)
from lfx_agent_skills.errors import ConfigError, SkillsError


class _Parent:
    def update_build_config(self, build_config, field_value, field_name=None):
        return dict(build_config)


class _ForgeComponent(ForgeHostComponentMixin, _Parent):
    git_host = "github"


class _StubComponent:
    git_host = "github"
    repository = "example-org/agent-skills"
    git_ref = "main"
    skills_root = "skills"
    auth_mode = "public"
    github_token = None
    token_env_var = None
    api_host = "api.github.com"
    timeout_seconds = 15
    ttl_seconds = 300
    refresh = False
    allow_stale = False
    invalidate_cache = False
    max_resource_bytes = 131072
    allowed_extensions = "md,txt"
    max_skills = 50
    skill_id = "skills/api-design"
    query = "design"
    resource_path = "references/guide.md"


def test_operator_inputs_and_provenance_status():
    names = {item.name for item in operator_inputs()}
    assert "repository" in names
    assert "github_token" in names
    stale = provenance_status(
        {
            "repository": "example-org/agent-skills",
            "resolved_commit": "a" * 40,
            "skills_root": "skills",
            "freshness": {"stale": True},
        }
    )
    assert "freshness=stale" in stale
    fresh = provenance_status(
        {
            "repository": "example-org/agent-skills",
            "resolved_commit": "b" * 40,
            "skills_root": "",
            "freshness": {},
        }
    )
    assert "root=/" in fresh


def test_forge_host_updates_api_host_and_icon():
    component = _ForgeComponent()
    config = {
        "git_host": {"value": "github"},
        "api_host": {"value": "api.github.com"},
    }
    updated = component.update_build_config(config, "gitlab", field_name="git_host")
    assert updated["api_host"]["value"] == "gitlab.com"
    updated["git_host"]["value"] = "gitlab"
    component.update_build_config(updated, "gitlab", field_name="skill_id")
    assert component.icon == "Gitlab"


def test_source_from_component_and_export():
    source = source_from_component(_StubComponent())
    assert source.repository == "example-org/agent-skills"
    exported = configuration_for_export(_StubComponent())
    assert exported["github_token"] == ""
    assert exported["skill_id"] == "skills/api-design"


def test_execute_redacts_configuration_and_skill_errors():
    broken = _StubComponent()
    broken.repository = ""
    with pytest.raises(ValueError):
        execute(broken, lambda _source: None)

    class _Raising:
        pass

    for name in _StubComponent.__dict__:
        if not name.startswith("_"):
            setattr(_Raising, name, getattr(_StubComponent, name))
    _Raising.github_token = "super-secret-token-value"

    def _boom(_source):
        raise SkillsError("failed with super-secret-token-value")

    with pytest.raises(ValueError) as exc:
        execute(_Raising(), _boom)
    assert "super-secret-token-value" not in str(exc.value)


def test_execute_maps_unexpected_errors():
    component = _StubComponent()

    def _crash(_source):
        raise RuntimeError("boom")

    with pytest.raises(ValueError, match="Skill request failed."):
        execute(component, _crash)


def test_export_blocks_credential_like_values():
    component = _StubComponent()
    component.repository = "ghp_secretlookslike/repo"
    with pytest.raises(ConfigError):
        configuration_for_export(component)
