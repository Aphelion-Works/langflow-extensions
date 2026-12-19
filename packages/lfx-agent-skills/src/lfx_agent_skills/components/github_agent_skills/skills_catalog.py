"""List skill metadata from the operator-approved repository."""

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


class GitHubSkillsCatalogComponent(ForgeHostComponentMixin, Component):
    display_name = "GitHub Skills Catalog"
    description = (
        "List approved Agent Skills in the configured GitHub or GitLab repository. "
        "Returns names, descriptions, stable ids, and the resolved commit. "
        "Does not load full instructions."
    )
    icon = GITHUB_BRAND_ICON
    documentation = "https://agentskills.io/specification"

    inputs = [
        *operator_inputs(),
        MessageTextInput(
            name="query",
            display_name="Search",
            required=False,
            tool_mode=True,
            info=(
                "Optional text matched against skill names and descriptions. "
                "Do not pass a repository, token, host, root, or file path."
            ),
        ),
    ]
    outputs = [
        Output(
            display_name="Catalog",
            name="list_skills",
            method="list_skills",
            types=["Data"],
            tool_mode=True,
            info=(
                "List skills available in the operator-approved repository. "
                "Use this before load_skill. The result is metadata only."
            ),
        )
    ]

    def list_skills(self) -> Data:
        query = getattr(self, "query", None)
        payload = execute(
            self,
            lambda source: SERVICE.list_skills(
                source, None if query is None else str(query)
            ),
        )
        self.status = provenance_status(payload)
        return Data(data=payload)
