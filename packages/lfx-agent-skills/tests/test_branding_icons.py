"""Vendor brand icons for Langflow UI (not generic Lucide placeholders)."""

from __future__ import annotations

import json
from pathlib import Path

from lfx_agent_skills.branding import (
    GITHUB_BRAND_ICON,
    GITLAB_BRAND_ICON,
    default_api_host_for,
    icon_for_git_host,
)
from lfx_agent_skills.components.github_agent_skills.skill_loader import (
    GitHubSkillLoaderComponent,
)
from lfx_agent_skills.components.github_agent_skills.skill_reference import (
    GitHubSkillReferenceComponent,
)
from lfx_agent_skills.components.github_agent_skills.skill_version import (
    GitHubSkillVersionComponent,
)
from lfx_agent_skills.components.github_agent_skills.skills_catalog import (
    GitHubSkillsCatalogComponent,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "lfx_agent_skills"

GITHUB_COMPONENTS = (
    GitHubSkillsCatalogComponent,
    GitHubSkillLoaderComponent,
    GitHubSkillReferenceComponent,
    GitHubSkillVersionComponent,
)


def test_github_components_use_github_brand_icon():
    assert GITHUB_BRAND_ICON == "Github"
    for component_type in GITHUB_COMPONENTS:
        assert component_type().icon == GITHUB_BRAND_ICON


def test_extension_bundle_uses_github_brand_icon():
    manifest = json.loads((SRC / "extension.json").read_text())
    bundle = manifest["bundles"][0]
    assert bundle["icon"] == GITHUB_BRAND_ICON
    assert bundle["display_name"] == "Git Agent Skills"


def test_gitlab_brand_icon_and_defaults():
    assert GITLAB_BRAND_ICON == "Gitlab"
    assert icon_for_git_host("gitlab") == GITLAB_BRAND_ICON
    assert icon_for_git_host("github") == GITHUB_BRAND_ICON
    assert default_api_host_for("gitlab") == "gitlab.com"
    assert default_api_host_for("github") == "api.github.com"


def test_component_icon_follows_git_host():
    component = GitHubSkillLoaderComponent()
    component.git_host = "gitlab"
    component.icon = icon_for_git_host(component.git_host)
    assert component.icon == GITLAB_BRAND_ICON
