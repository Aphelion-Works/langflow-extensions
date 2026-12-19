"""Shared operator fields and execution helpers for the bundle components.

The helper class is not a Langflow component. Bundle modules define the
component classes themselves so the v1.13.5 loader registers only those
classes.
"""

from __future__ import annotations

from lfx_agent_skills.config import build_source, export_configuration
from lfx_agent_skills.service import run_safely

_OPERATOR_FIELD_NAMES = (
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
)


def operator_inputs():
    """Return a fresh input list. Instances must not be shared across classes."""

    from lfx.io import (
        BoolInput,
        DropdownInput,
        IntInput,
        MessageTextInput,
        SecretStrInput,
    )

    return [
        DropdownInput(
            name="git_host",
            display_name="Git host",
            options=["github", "gitlab"],
            value="github",
            info="GitHub or GitLab (including self-managed). The agent cannot change the forge.",
        ),
        MessageTextInput(
            name="repository",
            display_name="Repository",
            required=True,
            info="Approved project as owner/name. The agent cannot change this.",
        ),
        MessageTextInput(
            name="git_ref",
            display_name="Git reference",
            value="main",
            required=True,
            info="Branch, tag, or full commit SHA. A branch is resolved once and reused until refresh or the cache TTL expires.",
        ),
        MessageTextInput(
            name="skills_root",
            display_name="Skills root",
            value="skills",
            info="Repository-relative directory that contains skill folders. Empty uses the repository root.",
        ),
        DropdownInput(
            name="auth_mode",
            display_name="Authentication",
            options=["public", "token"],
            value="public",
            info="Public sends no credential. Token uses a read-only secret or an environment variable name.",
        ),
        SecretStrInput(
            name="github_token",
            display_name="Personal access token",
            password=True,
            advanced=True,
            load_from_db=False,
            info="Read-only token for the selected Git host (GitHub Contents: read or GitLab read_api/read_repository). Never shown to the agent.",
        ),
        MessageTextInput(
            name="token_env_var",
            display_name="Token variable name",
            advanced=True,
            info="Optional environment variable name that holds the token. The flow stores the name, not the token. Overrides the secret field when set.",
        ),
        MessageTextInput(
            name="api_host",
            display_name="API host",
            value="api.github.com",
            advanced=True,
            info="Hostname only. Defaults to api.github.com or gitlab.com for GitLab.com. The agent cannot change the host.",
        ),
        IntInput(
            name="timeout_seconds",
            display_name="Timeout seconds",
            value=15,
            advanced=True,
            info="Per-request timeout. Authentication failures are not retried.",
        ),
        IntInput(
            name="ttl_seconds",
            display_name="Cache TTL seconds",
            value=300,
            advanced=True,
            info="How long a resolved commit and its files are reused. The cache key includes the commit and credential.",
        ),
        BoolInput(
            name="refresh",
            display_name="Refresh now",
            value=False,
            advanced=True,
            info="Resolve the reference again and bypass cached files for this run.",
        ),
        BoolInput(
            name="allow_stale",
            display_name="Allow stale cache",
            value=False,
            advanced=True,
            info="If the Git host cannot be reached, return the last copy from the same commit and mark it stale. A different commit is never substituted.",
        ),
        BoolInput(
            name="invalidate_cache",
            display_name="Clear cached data",
            value=False,
            advanced=True,
            info="Drop this credential's cached files and revision pin before the request.",
        ),
        IntInput(
            name="max_resource_bytes",
            display_name="Max resource bytes",
            value=131072,
            advanced=True,
        ),
        MessageTextInput(
            name="allowed_extensions",
            display_name="Allowed extensions",
            value="md,txt,yaml,yml,json,csv,toml,rst",
            advanced=True,
            info="Text extensions that can be read. Executable extensions are excluded unless you add them. Files are returned as text and never run.",
        ),
        IntInput(
            name="max_skills",
            display_name="Max skills",
            value=50,
            advanced=True,
            info="Catalog scan limit. A hit is reported as truncated rather than a complete list.",
        ),
    ]


def source_from_component(component):
    values = {name: _value(component, name) for name in _OPERATOR_FIELD_NAMES}
    return build_source(
        git_host=values["git_host"] or "github",
        repository=str(values["repository"] or ""),
        git_ref=values["git_ref"] if values["git_ref"] is not None else "main",
        skills_root=values["skills_root"]
        if values["skills_root"] is not None
        else "skills",
        auth_mode=values["auth_mode"] or "public",
        github_token=values["github_token"],
        token_env_var=values["token_env_var"],
        api_host=values["api_host"],
        timeout_seconds=values["timeout_seconds"],
        ttl_seconds=values["ttl_seconds"],
        refresh=values["refresh"],
        allow_stale=values["allow_stale"],
        invalidate_cache=values["invalidate_cache"],
        max_resource_bytes=values["max_resource_bytes"],
        allowed_extensions=values["allowed_extensions"],
        max_skills=values["max_skills"],
    )


def execute(component, action):
    """Build the approved source, run an action, and redact failures."""

    try:
        source = source_from_component(component)
    except Exception as exc:
        token = _value(component, "github_token")
        raise ValueError(_redact(str(exc), token)) from None
    return run_safely(
        lambda: action(source), [source.token, _value(component, "github_token")]
    )


def configuration_for_export(component) -> dict[str, object]:
    values = {name: _value(component, name) for name in _OPERATOR_FIELD_NAMES}
    values["skill_id"] = _value(component, "skill_id")
    values["query"] = _value(component, "query")
    values["resource_path"] = _value(component, "resource_path")
    return export_configuration(values)


def provenance_status(payload: dict) -> str:
    freshness = payload.get("freshness", {})
    state = (
        "stale" if isinstance(freshness, dict) and freshness.get("stale") else "fresh"
    )
    return (
        f"{payload.get('repository')}@{payload.get('resolved_commit')} "
        f"root={payload.get('skills_root') or '/'} freshness={state}"
    )


def _value(component, name: str):
    if not hasattr(component, name):
        return None
    return getattr(component, name)


def _redact(text: str, token) -> str:
    from lfx_agent_skills.redaction import redact

    secret = token if isinstance(token, str) else None
    return redact(text, [secret])
