"""Path rules for approved skill directories.

The agent may supply a skill id and a relative resource path. Both are
checked against the operator's skills root. Encoded traversal, absolute
paths, symlinks, and submodules are rejected before any file is fetched.
"""

from __future__ import annotations

import posixpath
import re
from urllib.parse import unquote

from lfx_agent_skills.errors import PathPolicyError

_SKILL_FILE = "SKILL.md"


def normalize_root(value: str | None) -> str:
    """Return a repository-relative skills root. Empty means the repo root."""

    text = "" if value is None else str(value).strip()
    if text in {"", "."}:
        return ""
    return _normalize_relative(text, code="invalid-root", label="Skills root")


def skill_id_from_markdown_path(path: str) -> str:
    parent = posixpath.dirname(path)
    return parent if parent else "."


def directory_name_for_skill(path: str, repo: str) -> str:
    parent = posixpath.dirname(path)
    if parent in {"", "."}:
        return repo
    return posixpath.basename(parent)


def normalize_skill_id(skill_id: str, skills_root: str) -> str:
    """Return the repository-relative skill directory for an agent-supplied id."""

    text = (skill_id or "").strip()
    if text in {"", "."}:
        directory = "."
    else:
        if text.endswith("/" + _SKILL_FILE) or text == _SKILL_FILE:
            text = posixpath.dirname(text) or "."
        directory = (
            "."
            if text == "."
            else _normalize_relative(text, code="invalid-skill-id", label="Skill id")
        )
    _require_under_root(
        directory if directory != "." else "", skills_root, label="Skill id"
    )
    return directory


def resolve_resource_path(skill_id: str, resource_path: str, skills_root: str) -> str:
    """Join a resource onto a skill directory and reject anything that escapes it."""

    skill_dir = normalize_skill_id(skill_id, skills_root)
    relative = _normalize_relative(
        resource_path, code="invalid-resource", label="Resource path"
    )
    if skill_dir == ".":
        joined = relative
        base = ""
    else:
        joined = _normalize_relative(
            posixpath.join(skill_dir, relative),
            code="invalid-resource",
            label="Resource path",
        )
        base = skill_dir
    if joined == base or not (joined.startswith(base + "/") if base else True):
        raise PathPolicyError(
            "Resource path escapes the selected skill directory.",
            code="path-escape",
        )
    if base and not joined.startswith(base + "/"):
        raise PathPolicyError(
            "Resource path escapes the selected skill directory.",
            code="path-escape",
        )
    _require_under_root(joined, skills_root, label="Resource path")
    return joined


def extension_allowed(path: str, allowed: frozenset[str]) -> None:
    suffix = posixpath.splitext(path)[1].lower().lstrip(".")
    if not suffix or suffix not in allowed:
        raise PathPolicyError(
            "Resource extension is not in the operator allowlist. Scripts are not read unless explicitly allowed, and they are never executed.",
            code="extension-blocked",
        )


def depth_under_root(directory: str, skills_root: str) -> int:
    if skills_root:
        if directory == skills_root:
            return 0
        prefix = skills_root + "/"
        if not directory.startswith(prefix):
            raise PathPolicyError(
                "Skill path is outside the skills root.", code="outside-root"
            )
        relative = directory[len(prefix) :]
    else:
        relative = "" if directory == "." else directory
    if not relative:
        return 0
    return len(relative.split("/"))


def is_under_root(path: str, skills_root: str) -> bool:
    if not skills_root:
        return True
    return path == skills_root or path.startswith(skills_root + "/")


def contained_by_prefix(path: str, prefixes: set[str]) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in prefixes)


def _require_under_root(path: str, skills_root: str, *, label: str) -> None:
    if not skills_root:
        return
    if path == skills_root or path.startswith(skills_root + "/"):
        return
    raise PathPolicyError(
        f"{label} is outside the configured skills root.", code="outside-root"
    )


def _normalize_relative(value: object, *, code: str, label: str) -> str:
    text = "" if value is None else str(value).strip()
    if not text or text == ".":
        raise PathPolicyError(f"{label} is empty.", code=code)
    if (
        "\x00" in text
        or "\\" in text
        or text.startswith("/")
        or re.match(r"^[A-Za-z]:", text)
    ):
        raise PathPolicyError(f"{label} must be a relative repository path.", code=code)
    if "%" in text:
        decoded = unquote(text)
        raise PathPolicyError(
            f"{label} must not use percent-encoding ({decoded!r} was rejected).",
            code="encoded-traversal",
        )
    if any(ord(char) < 32 for char in text):
        raise PathPolicyError(f"{label} contains a control character.", code=code)
    parts = text.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise PathPolicyError(
            f"{label} must not contain '.' or '..' segments.", code="path-escape"
        )
    normalized = posixpath.normpath("/".join(parts))
    if (
        normalized.startswith("..")
        or normalized.startswith("/")
        or normalized != "/".join(parts)
    ):
        raise PathPolicyError(
            f"{label} escapes the approved directory.", code="path-escape"
        )
    return normalized
