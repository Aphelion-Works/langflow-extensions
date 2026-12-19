"""Report the resolved commit and freshness for a skill source."""

from lfx.custom.custom_component.component import Component
from lfx.io import MessageTextInput, Output
from lfx.schema.data import Data

from lfx_agent_skills.branding import GITHUB_BRAND_ICON
from lfx_agent_skills.component_forge import ForgeHostComponentMixin
from lfx_agent_skills.component_support import (
    execute,
    operator_inputs,
    provenance_status,
)
from lfx_agent_skills.service import SERVICE


class GitHubSkillVersionComponent(ForgeHostComponentMixin, Component):
    display_name = "GitHub Skill Version"
    description = (
        "Show the repository, requested ref, resolved commit, skill path, and cache freshness. "
        "Use this to confirm a run stayed on one immutable revision."
    )
    icon = GITHUB_BRAND_ICON
    documentation = "https://agentskills.io/specification"

    inputs = [
        *operator_inputs(),
        MessageTextInput(
            name="skill_id",
            display_name="Skill",
            required=False,
            tool_mode=True,
            info="Optional skill id. Leave empty to report only the repository revision.",
        ),
    ]
    outputs = [
        Output(
            display_name="Version",
            name="get_skill_version",
            method="get_skill_version",
            types=["Data"],
            tool_mode=True,
            info=(
                "Return the operator-configured repository, requested ref, resolved commit, "
                "and freshness. An optional skill id adds that skill's path. "
                "This does not change the repository or ref."
            ),
        )
    ]

    def get_skill_version(self) -> Data:
        skill_id = getattr(self, "skill_id", None)
        text = (
            None if skill_id is None or str(skill_id).strip() == "" else str(skill_id)
        )
        payload = execute(self, lambda source: SERVICE.get_version(source, text))
        self.status = provenance_status(payload)
        return Data(data=payload)
