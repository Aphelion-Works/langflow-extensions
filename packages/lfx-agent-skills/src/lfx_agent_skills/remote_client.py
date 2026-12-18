"""Forge-specific read-only repository clients."""

from __future__ import annotations

from typing import Protocol

from lfx_agent_skills.config import SkillSource
from lfx_agent_skills.github_client import FileFetch, GitHubClient
from lfx_agent_skills.gitlab_client import GitLabClient


class RepositoryClient(Protocol):
    def resolve_commit(self, owner: str, repo: str, ref: str) -> str: ...

    def get_tree(self, owner: str, repo: str, commit: str) -> dict: ...

    def get_file(
        self,
        owner: str,
        repo: str,
        commit: str,
        path: str,
        *,
        etag: str | None,
        max_bytes: int,
    ) -> FileFetch: ...


def client_for_source(source: SkillSource) -> RepositoryClient:
    if source.git_host == "gitlab":
        return GitLabClient(
            source.endpoint, source.token, timeout=source.timeout_seconds
        )
    return GitHubClient(source.endpoint, source.token, timeout=source.timeout_seconds)