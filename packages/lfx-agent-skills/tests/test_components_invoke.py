from __future__ import annotations

from unittest.mock import patch

import pytest

lfx = pytest.importorskip("lfx")

from lfx_agent_skills.components.github_agent_skills.skill_loader import (  # noqa: E402
    GitHubSkillLoaderComponent,
)
from lfx_agent_skills.components.github_agent_skills.skill_reference import (  # noqa: E402
    GitHubSkillReferenceComponent,
)
from lfx_agent_skills.components.github_agent_skills.skill_version import (  # noqa: E402
    GitHubSkillVersionComponent,
)
from lfx_agent_skills.components.github_agent_skills.skills_catalog import (  # noqa: E402
    GitHubSkillsCatalogComponent,
)

_PAYLOAD = {
    "repository": "example-org/agent-skills",
    "resolved_commit": "a" * 40,
    "skills_root": "skills",
    "freshness": {"stale": False},
    "instructions": "Approved body.",
    "text": "Reference text.",
    "skills": [],
}


@patch(
    "lfx_agent_skills.components.github_agent_skills.skills_catalog.execute",
    return_value=_PAYLOAD,
)
def test_catalog_component_sets_status(mock_execute):
    component = GitHubSkillsCatalogComponent()
    component.query = "design"
    result = component.list_skills()
    assert result.data["repository"] == "example-org/agent-skills"
    assert "freshness=fresh" in component.status
    mock_execute.assert_called_once()


@patch(
    "lfx_agent_skills.components.github_agent_skills.skill_loader.execute",
    return_value=_PAYLOAD,
)
def test_loader_component_builds_message(mock_execute):
    component = GitHubSkillLoaderComponent()
    component.skill_id = "skills/api-design"
    data = component.load_skill()
    assert data.data["instructions"] == "Approved body."
    message = component.build_skill_message()
    assert message.text == "Approved body."
    assert mock_execute.call_count == 2


@patch(
    "lfx_agent_skills.components.github_agent_skills.skill_reference.execute",
    return_value=_PAYLOAD,
)
def test_reference_component_returns_text(mock_execute):
    component = GitHubSkillReferenceComponent()
    component.skill_id = "skills/api-design"
    component.resource_path = "references/api-guidelines.md"
    data = component.read_reference()
    assert data.data["text"] == "Reference text."
    message = component.build_reference_message()
    assert message.text == "Reference text."
    assert mock_execute.call_count == 2


@patch(
    "lfx_agent_skills.components.github_agent_skills.skill_version.execute",
    return_value=_PAYLOAD,
)
def test_version_component_handles_optional_skill_id(mock_execute):
    component = GitHubSkillVersionComponent()
    component.skill_id = ""
    result = component.get_skill_version()
    assert result.data["resolved_commit"] == "a" * 40
    mock_execute.assert_called_once()
