"""Shared forge UI behaviour for Agent Skills components."""

from __future__ import annotations

from lfx_agent_skills.branding import default_api_host_for, icon_for_git_host


class ForgeHostComponentMixin:
    """Sync API host defaults and palette icon when the operator changes git host."""

    def update_build_config(self, build_config, field_value, field_name=None):
        build_config = super().update_build_config(build_config, field_value, field_name)
        if field_name == "git_host":
            host = field_value or "github"
            if "api_host" in build_config:
                build_config["api_host"]["value"] = default_api_host_for(host)
        current_host = (
            build_config.get("git_host", {}).get("value")
            if isinstance(build_config.get("git_host"), dict)
            else getattr(self, "git_host", "github")
        )
        self.icon = icon_for_git_host(current_host)
        return build_config