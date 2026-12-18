"""Tool schemas against the installed lfx. Skipped when lfx is absent."""

from __future__ import annotations

import pytest

lfx = pytest.importorskip("lfx")
pytest.importorskip("lfx.base.tools.component_tool")

from lfx.base.tools.component_tool import ComponentToolkit  # noqa: E402

from lfx_agent_skills.components.github_agent_skills.skill_loader import GitHubSkillLoaderComponent  # noqa: E402
from lfx_agent_skills.components.github_agent_skills.skill_reference import GitHubSkillReferenceComponent  # noqa: E402
from lfx_agent_skills.components.github_agent_skills.skill_version import GitHubSkillVersionComponent  # noqa: E402
from lfx_agent_skills.components.github_agent_skills.skills_catalog import GitHubSkillsCatalogComponent  # noqa: E402

OPERATOR_FIELDS = {
    "git_host",
    "repository",
    "git_ref",
    "skills_root",
    "auth_mode",
    "github_token",
    "token_env_var",
    "api_host",
    "timeout_seconds",
    "ttl_seconds",
    "refresh",
    "allow_stale",
    "invalidate_cache",
    "max_resource_bytes",
    "allowed_extensions",
    "max_skills",
}


def _tool(component):
    tools = ComponentToolkit(component=component).get_tools()
    assert len(tools) == 1
    schema = tools[0].args_schema.model_json_schema()
    return tools[0].name, set(schema.get("properties", {}))


def test_lfx_version_is_the_desktop_line():
    from importlib.metadata import version

    assert version("lfx").startswith("1.13.")


@pytest.mark.parametrize(
    ("component_type", "tool_name", "arguments"),
    [
        (GitHubSkillsCatalogComponent, "list_skills", {"query"}),
        (GitHubSkillLoaderComponent, "load_skill", {"skill_id"}),
        (GitHubSkillReferenceComponent, "read_reference", {"skill_id", "resource_path"}),
        (GitHubSkillVersionComponent, "get_skill_version", {"skill_id"}),
    ],
)
def test_tool_arguments_exclude_operator_settings(component_type, tool_name, arguments):
    name, properties = _tool(component_type())
    assert name == tool_name
    assert properties == arguments
    assert OPERATOR_FIELDS.isdisjoint(properties)
    token = next(item for item in component_type().inputs if item.name == "github_token")
    assert token.password is True
    assert not getattr(token, "tool_mode", False)
