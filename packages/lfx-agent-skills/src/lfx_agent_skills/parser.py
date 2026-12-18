"""Safe Agent Skills frontmatter parser.

This parser accepts the mapping subset used by SKILL.md. It rejects tags,
anchors, aliases, and arbitrary objects. ``allowed-tools`` is returned as
descriptive text and is never applied as a permission.
"""

from __future__ import annotations

import re

from lfx_agent_skills.errors import SkillParseError

MAX_SKILL_BYTES = 256 * 1024
MAX_FRONTMATTER_BYTES = 16 * 1024
MAX_DESCRIPTION = 1024
MAX_COMPATIBILITY = 500
MAX_METADATA_KEYS = 32
MAX_METADATA_VALUE = 256

_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_KNOWN_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}


class ParsedSkill:
    """A validated skill document. Instructions are the Markdown body."""

    def __init__(
        self,
        *,
        name: str,
        description: str,
        body: str,
        license_name: str | None,
        compatibility: str | None,
        metadata: dict[str, str],
        allowed_tools: str | None,
    ) -> None:
        self.name = name
        self.description = description
        self.body = body
        self.license_name = license_name
        self.compatibility = compatibility
        self.metadata = metadata
        self.allowed_tools = allowed_tools

    def prerequisites_note(self) -> str | None:
        if not self.compatibility:
            return None
        return (
            "The skill declares compatibility requirements. They are descriptive only and "
            f"do not grant tools or access: {self.compatibility}"
        )


def parse_skill_markdown(text: str, *, directory_name: str) -> ParsedSkill:
    """Parse UTF-8 skill text and require the spec's name and description."""

    if "\x00" in text:
        raise SkillParseError("SKILL.md contains a NUL byte.", code="invalid-skill")
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_SKILL_BYTES:
        raise SkillParseError(
            "SKILL.md exceeds the size limit.", code="skill-too-large"
        )
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise SkillParseError(
            "SKILL.md is missing YAML frontmatter.", code="missing-frontmatter"
        )
    end = next(
        (
            index
            for index, line in enumerate(lines[1:], start=1)
            if line.strip() == "---"
        ),
        None,
    )
    if end is None:
        raise SkillParseError(
            "SKILL.md frontmatter is not closed.", code="invalid-frontmatter"
        )
    raw_lines = lines[1:end]
    raw_bytes = "\n".join(raw_lines).encode("utf-8")
    if len(raw_bytes) > MAX_FRONTMATTER_BYTES:
        raise SkillParseError(
            "SKILL.md frontmatter exceeds the size limit.", code="frontmatter-too-large"
        )
    mapping, consumed = _parse_mapping(raw_lines, 0, 0)
    if consumed < len(raw_lines):
        raise SkillParseError(
            "SKILL.md frontmatter has trailing content.", code="invalid-frontmatter"
        )
    unknown = sorted(set(mapping) - _KNOWN_KEYS)
    if unknown:
        raise SkillParseError(
            "SKILL.md frontmatter has unsupported fields: " + ", ".join(unknown),
            code="unsupported-field",
        )
    name = _require_string(mapping, "name")
    description = _require_string(mapping, "description")
    if not _NAME_RE.fullmatch(name) or len(name) > 64:
        raise SkillParseError(
            "Skill name must be 1-64 lowercase letters, numbers, and single hyphens.",
            code="invalid-name",
        )
    if name != directory_name:
        raise SkillParseError(
            f"Skill name {name!r} does not match its directory {directory_name!r}.",
            code="name-mismatch",
        )
    if not description or len(description) > MAX_DESCRIPTION:
        raise SkillParseError(
            "Skill description must be 1-1024 characters.", code="invalid-description"
        )
    license_name = _optional_string(mapping, "license")
    compatibility = _optional_string(mapping, "compatibility")
    if compatibility is not None and (
        not compatibility or len(compatibility) > MAX_COMPATIBILITY
    ):
        raise SkillParseError(
            "Skill compatibility must be 1-500 characters.",
            code="invalid-compatibility",
        )
    metadata = _metadata(mapping.get("metadata"))
    allowed = _optional_string(mapping, "allowed-tools")
    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    return ParsedSkill(
        name=name,
        description=description,
        body=body,
        license_name=license_name,
        compatibility=compatibility,
        metadata=metadata,
        allowed_tools=allowed,
    )


def _require_string(mapping: dict, key: str) -> str:
    if key not in mapping:
        raise SkillParseError(f"SKILL.md is missing {key}.", code="missing-field")
    value = mapping[key]
    if not isinstance(value, str):
        raise SkillParseError(
            f"SKILL.md field {key} must be a string.", code="invalid-field"
        )
    return value.strip()


def _optional_string(mapping: dict, key: str) -> str | None:
    if key not in mapping:
        return None
    value = mapping[key]
    if not isinstance(value, str):
        raise SkillParseError(
            f"SKILL.md field {key} must be a string.", code="invalid-field"
        )
    stripped = value.strip()
    return stripped or None


def _metadata(value: object) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SkillParseError(
            "SKILL.md metadata must be a map of strings.", code="invalid-metadata"
        )
    if len(value) > MAX_METADATA_KEYS:
        raise SkillParseError(
            "SKILL.md metadata has too many keys.", code="invalid-metadata"
        )
    result: dict[str, str] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not isinstance(item, str):
            raise SkillParseError(
                "SKILL.md metadata values must be strings.", code="invalid-metadata"
            )
        if len(item) > MAX_METADATA_VALUE:
            raise SkillParseError(
                "SKILL.md metadata value is too long.", code="invalid-metadata"
            )
        result[key] = item
    return result


def _parse_mapping(lines: list[str], index: int, indent: int) -> tuple[dict, int]:
    mapping: dict = {}
    while index < len(lines):
        line = lines[index]
        if not line.strip() or line.lstrip().startswith("#"):
            index += 1
            continue
        if "\t" in line:
            raise SkillParseError(
                "Tabs are not allowed in SKILL.md frontmatter.",
                code="invalid-frontmatter",
            )
        current = len(line) - len(line.lstrip(" "))
        if current < indent:
            break
        if current != indent:
            raise SkillParseError(
                "SKILL.md frontmatter indentation is not valid.",
                code="invalid-frontmatter",
            )
        stripped = line.strip()
        if stripped.startswith(("- ", "!", "&", "*", "?", "<<")):
            raise SkillParseError(
                "SKILL.md frontmatter contains an unsupported YAML construct.",
                code="unsafe-yaml",
            )
        key, separator, rest = stripped.partition(":")
        if not separator or not _KEY_RE.fullmatch(key):
            raise SkillParseError(
                "SKILL.md frontmatter key is not valid.", code="invalid-frontmatter"
            )
        if key in mapping:
            raise SkillParseError(
                f"SKILL.md frontmatter repeats {key}.", code="duplicate-key"
            )
        value_text = rest[1:] if rest.startswith(" ") else rest
        if value_text[:1] in {"|", ">"}:
            scalar, index = _parse_block(lines, index + 1, indent, value_text[0])
            mapping[key] = scalar
            continue
        if value_text == "":
            index += 1
            if index < len(lines) and lines[index].strip():
                nested_indent = len(lines[index]) - len(lines[index].lstrip(" "))
                if nested_indent > indent:
                    nested, index = _parse_mapping(lines, index, nested_indent)
                    mapping[key] = nested
                    continue
            mapping[key] = ""
            continue
        mapping[key] = _parse_scalar(value_text)
        index += 1
    return mapping, index


def _parse_block(
    lines: list[str], index: int, parent_indent: int, style: str
) -> tuple[str, int]:
    collected: list[str] = []
    block_indent: int | None = None
    while index < len(lines):
        line = lines[index]
        if line.strip() == "":
            collected.append("")
            index += 1
            continue
        if "\t" in line:
            raise SkillParseError(
                "Tabs are not allowed in SKILL.md frontmatter.",
                code="invalid-frontmatter",
            )
        current = len(line) - len(line.lstrip(" "))
        if current <= parent_indent:
            break
        if block_indent is None:
            block_indent = current
        if current < block_indent:
            raise SkillParseError(
                "SKILL.md block scalar indentation is not valid.",
                code="invalid-frontmatter",
            )
        collected.append(line[block_indent:])
        index += 1
    while collected and collected[-1] == "":
        collected.pop()
    if style == ">":
        return " ".join(part for part in collected if part != "").strip(), index
    return "\n".join(collected).strip(), index


def _parse_scalar(value: str) -> str:
    text = value.strip()
    if not text:
        return ""
    if text[0] in {"!", "&", "*"} or "!!" in text or text.startswith("<<"):
        raise SkillParseError(
            "Unsafe YAML is rejected in SKILL.md frontmatter.", code="unsafe-yaml"
        )
    if text[0] in {'"', "'"}:
        return _unquote(text)
    if " #" in text:
        text = text.split(" #", 1)[0].rstrip()
    return text


def _unquote(text: str) -> str:
    quote = text[0]
    if len(text) < 2 or not text.endswith(quote):
        raise SkillParseError(
            "SKILL.md string is not closed.", code="invalid-frontmatter"
        )
    inner = text[1:-1]
    if quote == "'":
        if "'" in inner.replace("''", ""):
            raise SkillParseError(
                "SKILL.md string is not valid.", code="invalid-frontmatter"
            )
        return inner.replace("''", "'")
    if "\\" in inner:
        inner = (
            inner.replace(r"\n", "\n")
            .replace(r"\t", "\t")
            .replace(r"\\", "\\")
            .replace(r"\"", '"')
        )
    return inner
