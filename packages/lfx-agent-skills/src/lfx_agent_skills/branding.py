"""Langflow Desktop icon keys for vendor marks (see frontend lazyIconsMapping).

Use these for component ``icon`` fields and bundle ``icon`` in ``extension.json``.
They resolve to brand SVGs, not generic Lucide placeholders.
"""

# Official GitHub mark (@/icons/github).
GITHUB_BRAND_ICON = "Github"

# Official GitLab mark (Lucide simple-icons gitlab in Langflow 1.13.x).
GITLAB_BRAND_ICON = "Gitlab"


def icon_for_git_host(git_host: str | None) -> str:
    if (git_host or "github").strip().lower() == "gitlab":
        return GITLAB_BRAND_ICON
    return GITHUB_BRAND_ICON


def default_api_host_for(git_host: str | None) -> str:
    if (git_host or "github").strip().lower() == "gitlab":
        return "gitlab.com"
    return "api.github.com"