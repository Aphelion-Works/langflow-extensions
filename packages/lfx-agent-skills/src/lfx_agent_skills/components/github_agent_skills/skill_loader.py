"""Load one skill's Markdown instructions."""

from lfx.custom.custom_component.component import Component
from lfx.io import MessageTextInput, Output
from lfx.schema.data import Data
from lfx.schema.message import Message

from lfx_agent_skills.branding import GITHUB_BRAND_ICON
from lfx_agent_skills.component_forge import ForgeHostComponentMixin
from lfx_agent_skills.component_support import (
    execute,
    operator_inputs,
    provenance_status,
)
from lfx_agent_skills.service import SERVICE


class GitHubSkillLoaderComponent(ForgeHostComponentMixin, Component):
    display_name = "GitHub Skill Loader"
    description = (
        "Load the full instructions for one approved skill. "
        "Wire Skill instructions into a Prompt Template for a fixed skill. "
        "In Tool Mode, the agent supplies only the skill id from list_skills."
    )
    icon = GITHUB_BRAND_ICON
    documentation = "https://agentskills.io/specification"

    inputs = [
        *operator_inputs(),
        MessageTextInput(
            name="skill_id",
            display_name="Skill",
            required=True,
            tool_mode=True,
            info=(
                "Stable skill id returned by the catalog, such as skills/api-design. "
                "This selects a skill inside the operator-approved root. It cannot change the repository."
            ),
        ),
    ]
    outputs = [
        Output(
            display_name="Skill instructions",
            name="skill_instructions",
            method="build_skill_message",
            types=["Message"],
            tool_mode=False,
            info="Markdown instructions for a Prompt Template or Agent input.",
        ),
        Output(
            display_name="Loaded skill",
            name="load_skill",
            method="load_skill",
            types=["Data"],
            tool_mode=True,
            info=(
                "Load the full approved instructions for one skill id, plus the repository path "
                "and resolved commit. Do not pass a repository, token, host, or root."
            ),
        ),
    ]

    def load_skill(self) -> Data:
        payload = self._load()
        self.status = provenance_status(payload)
        return Data(data=payload)

    def build_skill_message(self) -> Message:
        payload = self._load()
        self.status = provenance_status(payload)
        return Message(text=str(payload["instructions"]))

    def _load(self) -> dict:
        skill_id = getattr(self, "skill_id", "")
        return execute(
            self, lambda source: SERVICE.load_skill(source, str(skill_id or ""))
        )
