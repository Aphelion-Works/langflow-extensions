"""Revision-pinned catalog, skill loading, and reference reads."""

from __future__ import annotations

import json
from dataclasses import dataclass

from lfx_agent_skills.cache import GLOBAL_CACHE, ContentCache
from lfx_agent_skills.catalog import catalog_entry, parse_skill_file, select_skill_paths
from lfx_agent_skills.config import SkillSource
from lfx_agent_skills.errors import (
    GitHubError,
    PathPolicyError,
    SkillParseError,
    SkillsError,
)
from lfx_agent_skills.github_client import GitHubClient
from lfx_agent_skills.parser import MAX_SKILL_BYTES, ParsedSkill
from lfx_agent_skills.resource_policy import (
    extension_allowed,
    normalize_skill_id,
    resolve_resource_path,
    skill_id_from_markdown_path,
)

_QUERY_LIMIT = 200


@dataclass
class _Revision:
    commit: str
    age_seconds: int
    stale: bool
    cached: bool


class SkillService:
    """Shared GitHub, cache, and path policy used by every component."""

    def __init__(self, cache: ContentCache | None = None) -> None:
        self.cache = cache or GLOBAL_CACHE

    def list_skills(
        self, source: SkillSource, query: str | None = None
    ) -> dict[str, object]:
        self._prepare(source)
        revision = self._revision(source)
        client = self._client(source)
        try:
            tree = self._tree(source, client, revision)
        except GitHubError:
            raise
        paths, skipped, truncated = select_skill_paths(tree, source)
        skills: list[dict[str, object]] = []
        for path in paths:
            try:
                parsed = self._load_skill_file(source, client, revision, path)
            except SkillParseError as exc:
                skipped.append({"path": path, "reason": str(exc)})
                continue
            except GitHubError as exc:
                if exc.code not in {
                    "not-found",
                    "not-a-file",
                    "invalid-content",
                    "too-large",
                    "not-inline",
                    "symlink",
                    "submodule",
                }:
                    raise
                skipped.append({"path": path, "reason": str(exc)})
                continue
            skills.append(catalog_entry(path, parsed))
        needle = (query or "").strip().casefold()
        if len(needle) > _QUERY_LIMIT:
            raise PathPolicyError(
                "Skill search text is too long.", code="invalid-query"
            )
        if needle:
            skills = [
                skill
                for skill in skills
                if needle in str(skill["name"]).casefold()
                or needle in str(skill["description"]).casefold()
            ]
        names: dict[str, int] = {}
        for skill in skills:
            names[str(skill["name"])] = names.get(str(skill["name"]), 0) + 1
        duplicates = sorted(name for name, count in names.items() if count > 1)
        payload = self._provenance(source, revision)
        payload.update(
            {
                "skills": skills,
                "skipped": skipped,
                "truncated": truncated,
                "complete": not truncated,
                "duplicate_names": duplicates,
            }
        )
        return payload

    def load_skill(self, source: SkillSource, skill_id: str) -> dict[str, object]:
        self._prepare(source)
        revision = self._revision(source)
        path = self._skill_markdown_path(source, skill_id)
        parsed = self._load_skill_file(source, self._client(source), revision, path)
        payload = self._provenance(source, revision)
        payload.update(
            {
                "id": skill_id_from_markdown_path(path),
                "name": parsed.name,
                "description": parsed.description,
                "path": path,
                "instructions": parsed.body,
                "compatibility": parsed.compatibility,
                "metadata": parsed.metadata,
                "allowed_tools_metadata": parsed.allowed_tools,
                "prerequisites_note": parsed.prerequisites_note(),
                "allowed_tools_enforced": False,
            }
        )
        return payload

    def read_reference(
        self, source: SkillSource, skill_id: str, resource_path: str
    ) -> dict[str, object]:
        self._prepare(source)
        revision = self._revision(source)
        skill_path = self._skill_markdown_path(source, skill_id)
        self._load_skill_file(source, self._client(source), revision, skill_path)
        path = resolve_resource_path(skill_id, resource_path, source.skills_root)
        extension_allowed(path, source.allowed_extensions)
        data = self._read_bytes(
            source,
            self._client(source),
            revision,
            path,
            max_bytes=source.max_resource_bytes,
        )
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise SkillParseError(
                "Resource is not UTF-8 text.", code="invalid-encoding"
            ) from None
        if "\x00" in text:
            raise SkillParseError(
                "Resource is not a text file.", code="binary-rejected"
            )
        payload = self._provenance(source, revision)
        payload.update(
            {
                "skill_id": normalize_skill_id(skill_id, source.skills_root),
                "path": path,
                "text": text,
                "interpreted_as": "text",
                "executable": False,
            }
        )
        return payload

    def get_version(
        self, source: SkillSource, skill_id: str | None = None
    ) -> dict[str, object]:
        self._prepare(source)
        revision = self._revision(source)
        payload = self._provenance(source, revision)
        if skill_id and str(skill_id).strip():
            path = self._skill_markdown_path(source, skill_id)
            self._load_skill_file(source, self._client(source), revision, path)
            payload["skill_id"] = skill_id_from_markdown_path(path)
            payload["skill_path"] = path
        else:
            payload["skill_id"] = None
            payload["skill_path"] = None
        return payload

    def _prepare(self, source: SkillSource) -> None:
        if source.invalidate_cache:
            self.cache.clear(source.auth_fingerprint)

    def _client(self, source: SkillSource) -> GitHubClient:
        return GitHubClient(
            source.endpoint, source.token, timeout=source.timeout_seconds
        )

    def _revision(self, source: SkillSource) -> _Revision:
        key = (
            source.endpoint.origin,
            source.owner,
            source.repo,
            source.requested_ref,
            source.auth_fingerprint,
            "pin",
        )
        if not source.refresh:
            cached = self.cache.get_pin(
                key, ttl_seconds=source.ttl_seconds, allow_expired=False
            )
            if cached is not None:
                return _Revision(
                    commit=str(cached.payload),
                    age_seconds=cached.age_seconds,
                    stale=False,
                    cached=True,
                )
        try:
            commit = self._client(source).resolve_commit(
                source.owner, source.repo, source.requested_ref
            )
        except GitHubError:
            if source.allow_stale:
                stale = self.cache.get_pin(
                    key, ttl_seconds=source.ttl_seconds, allow_expired=True
                )
                if stale is not None:
                    return _Revision(
                        commit=str(stale.payload),
                        age_seconds=stale.age_seconds,
                        stale=True,
                        cached=True,
                    )
            raise
        self.cache.put_pin(key, commit)
        return _Revision(commit=commit, age_seconds=0, stale=False, cached=False)

    def _tree(
        self, source: SkillSource, client: GitHubClient, revision: _Revision
    ) -> dict:
        commit = revision.commit
        key = (
            source.endpoint.origin,
            source.owner,
            source.repo,
            commit,
            ":tree",
            source.auth_fingerprint,
        )
        if not source.refresh:
            cached = self.cache.get(
                key, ttl_seconds=source.ttl_seconds, allow_expired=False
            )
            if cached is not None and isinstance(cached.payload, bytes):
                return json.loads(cached.payload.decode("utf-8"))
        try:
            payload = client.get_tree(source.owner, source.repo, commit)
        except GitHubError:
            if source.allow_stale:
                stale = self.cache.get(
                    key, ttl_seconds=source.ttl_seconds, allow_expired=True
                )
                if stale is not None and isinstance(stale.payload, bytes):
                    revision.stale = True
                    return json.loads(stale.payload.decode("utf-8"))
            raise
        self.cache.put(
            key, json.dumps(payload, sort_keys=True).encode("utf-8"), etag=None
        )
        return payload

    def _load_skill_file(
        self,
        source: SkillSource,
        client: GitHubClient,
        revision: _Revision,
        path: str,
    ) -> ParsedSkill:
        data = self._read_bytes(
            source, client, revision, path, max_bytes=MAX_SKILL_BYTES
        )
        return parse_skill_file(path, data, repo=source.repo)

    def _read_bytes(
        self,
        source: SkillSource,
        client: GitHubClient,
        revision: _Revision,
        path: str,
        *,
        max_bytes: int,
    ) -> bytes:
        commit = revision.commit
        key = (
            source.endpoint.origin,
            source.owner,
            source.repo,
            commit,
            path,
            source.auth_fingerprint,
        )
        cached = (
            None
            if source.refresh
            else self.cache.get(
                key, ttl_seconds=source.ttl_seconds, allow_expired=False
            )
        )
        if cached is not None and isinstance(cached.payload, bytes):
            return cached.payload
        expired = self.cache.get(
            key, ttl_seconds=source.ttl_seconds, allow_expired=True
        )
        etag = expired.etag if expired is not None else None
        try:
            fetched = client.get_file(
                source.owner,
                source.repo,
                commit,
                path,
                etag=etag,
                max_bytes=max_bytes,
            )
        except GitHubError:
            fallback = (
                expired
                if expired is not None and isinstance(expired.payload, bytes)
                else None
            )
            if source.allow_stale and fallback is not None:
                revision.stale = True
                return fallback.payload
            raise
        if fetched.not_modified:
            if expired is not None and isinstance(expired.payload, bytes):
                self.cache.touch(key, etag=fetched.etag)
                return expired.payload
            raise GitHubError(
                "GitHub returned not-modified without a cached file.", code="cache-miss"
            )
        self.cache.put(key, fetched.body, etag=fetched.etag)
        return fetched.body

    def _skill_markdown_path(self, source: SkillSource, skill_id: str) -> str:
        directory = normalize_skill_id(skill_id, source.skills_root)
        if directory == ".":
            return "SKILL.md"
        return f"{directory}/SKILL.md"

    def _provenance(
        self, source: SkillSource, revision: _Revision
    ) -> dict[str, object]:
        return {
            "repository": source.repository,
            "api_host": source.endpoint.host,
            "requested_ref": source.requested_ref,
            "resolved_commit": revision.commit,
            "skills_root": source.skills_root,
            "auth": "token" if source.token else "public",
            "freshness": {
                "stale": revision.stale,
                "cached": revision.cached,
                "age_seconds": revision.age_seconds,
                "unverified": revision.stale,
                "commit": revision.commit,
            },
        }


SERVICE = SkillService()


def run_safely(action, secrets: list[str | None]):
    """Run an operation and return a redacted ``ValueError`` on failure."""

    from lfx_agent_skills.redaction import redact

    try:
        return action()
    except SkillsError as exc:
        raise ValueError(redact(str(exc), secrets)) from None
    except Exception:
        raise ValueError("Skill request failed.") from None
