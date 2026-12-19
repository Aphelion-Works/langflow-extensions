"""Read one text resource from inside a selected skill directory."""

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


class GitHubSkillReferenceComponent(ForgeHostComponentMixin, Component):
    display_name = "GitHub Skill Reference"
    description = (
        "Read one approved text reference from inside a skill directory. "
        "Paths outside that directory are rejected. Repository scripts are not executed."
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
            info="Stable skill id returned by the catalog. The repository and root stay on the component.",
        ),
        MessageTextInput(
            name="resource_path",
            display_name="Resource path",
            required=True,
            tool_mode=True,
            info=(
                "Path relative to the skill directory, such as references/api-guidelines.md. "
                "Absolute paths, encoded traversal, and paths outside the skill are rejected."
            ),
        ),
    ]
    outputs = [
        Output(
            display_name="Reference text",
            name="reference_text",
            method="build_reference_message",
            types=["Message"],
            tool_mode=False,
        ),
        Output(
            display_name="Reference",
            name="read_reference",
            method="read_reference",
            types=["Data"],
            tool_mode=True,
            info=(
                "Read one allowlisted text file from the selected skill directory. "
                "The result is data, not an executed script."
            ),
        ),
    ]

    def read_reference(self) -> Data:
        payload = self._read()
        self.status = provenance_status(payload)
        return Data(data=payload)

    def build_reference_message(self) -> Message:
        payload = self._read()
        self.status = provenance_status(payload)
        return Message(text=str(payload["text"]))

    def _read(self) -> dict:
        skill_id = getattr(self, "skill_id", "")
        resource_path = getattr(self, "resource_path", "")
        return execute(
            self,
            lambda source: SERVICE.read_reference(
                source, str(skill_id or ""), str(resource_path or "")
            ),
        )
