"""Discover SKILL.md files from one immutable Git tree."""

from __future__ import annotations

import posixpath

from lfx_agent_skills.config import SkillSource
from lfx_agent_skills.errors import PathPolicyError, SkillParseError
from lfx_agent_skills.parser import ParsedSkill, parse_skill_markdown
from lfx_agent_skills.resource_policy import (
    contained_by_prefix,
    depth_under_root,
    directory_name_for_skill,
    is_under_root,
    skill_id_from_markdown_path,
)

_SKILL_FILE = "SKILL.md"


def select_skill_paths(
    tree_payload: dict, source: SkillSource
) -> tuple[list[str], list[dict[str, str]], bool]:
    """Return skill markdown paths, skip notes, and whether the scan is incomplete."""

    entries = tree_payload.get("tree", [])
    truncated = bool(tree_payload.get("truncated"))
    skipped: list[dict[str, str]] = []
    if not isinstance(entries, list):
        return (
            [],
            [{"path": source.skills_root or ".", "reason": "GitHub tree was empty."}],
            True,
        )

    submodules: set[str] = set()
    symlinks: set[str] = set()
    skill_files: list[str] = []
    seen = 0
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        path = entry.get("path")
        if not isinstance(path, str) or not is_under_root(path, source.skills_root):
            continue
        seen += 1
        if seen > source.max_tree_entries:
            truncated = True
            break
        mode = str(entry.get("mode", ""))
        entry_type = entry.get("type")
        if mode == "160000" or entry_type == "commit":
            submodules.add(path)
            continue
        if mode == "120000" or entry_type == "symlink":
            symlinks.add(path)
            continue
        if (
            posixpath.basename(path) == _SKILL_FILE
            and entry_type == "blob"
            and mode in {"100644", "100755"}
        ):
            skill_files.append(path)

    skill_files.sort(key=lambda item: (item.count("/"), item))
    kept: list[str] = []
    owned: list[str] = []
    for path in skill_files:
        if contained_by_prefix(path, submodules):
            skipped.append(
                {
                    "path": path,
                    "reason": "Skipped a submodule; submodules are not followed.",
                }
            )
            continue
        if path in symlinks or contained_by_prefix(posixpath.dirname(path), symlinks):
            skipped.append(
                {
                    "path": path,
                    "reason": "Skipped a symlink; symlinks are not followed.",
                }
            )
            continue
        skill_dir = skill_id_from_markdown_path(path)
        directory = source.skills_root if skill_dir == "." else skill_dir
        try:
            depth = depth_under_root(
                directory if directory else ".", source.skills_root
            )
        except PathPolicyError as exc:
            skipped.append({"path": path, "reason": str(exc)})
            continue
        if depth > source.max_depth:
            truncated = True
            skipped.append(
                {
                    "path": path,
                    "reason": "Skipped because it is deeper than the traversal limit.",
                }
            )
            continue
        if any(
            skill_dir == owner or skill_dir.startswith(owner + "/") for owner in owned
        ):
            skipped.append(
                {
                    "path": path,
                    "reason": "Skipped because it is inside another skill directory.",
                }
            )
            continue
        if len(kept) >= source.max_skills:
            truncated = True
            skipped.append(
                {
                    "path": path,
                    "reason": "Skipped because the catalog limit was reached.",
                }
            )
            continue
        kept.append(path)
        owned.append(skill_dir)
    return kept, skipped, truncated


def parse_skill_file(path: str, data: bytes, *, repo: str) -> ParsedSkill:
    """Decode one SKILL.md and validate it against its directory name."""

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise SkillParseError(
            "SKILL.md is not UTF-8 text.", code="invalid-encoding"
        ) from None
    if "\x00" in text:
        raise SkillParseError("SKILL.md contains a NUL byte.", code="invalid-skill")
    return parse_skill_markdown(
        text, directory_name=directory_name_for_skill(path, repo)
    )


def catalog_entry(path: str, skill: ParsedSkill) -> dict[str, object]:
    """Metadata only. The instruction body is intentionally absent."""

    return {
        "id": skill_id_from_markdown_path(path),
        "name": skill.name,
        "description": skill.description,
        "path": path,
        "compatibility": skill.compatibility,
        "allowed_tools_metadata": skill.allowed_tools,
    }
