import pytest
from lfx_agent_skills.errors import SkillParseError
from lfx_agent_skills.parser import MAX_SKILL_BYTES, parse_skill_markdown


def _document(frontmatter: str, body: str = "Instructions.") -> str:
    return f"---\n{frontmatter}\n---\n{body}\n"


def test_parses_standard_frontmatter_and_keeps_the_body():
    parsed = parse_skill_markdown(
        _document(
            "name: api-design\ndescription: Design and review APIs.\nlicense: Apache-2.0\n"
            "compatibility: Requires nothing from this loader.\nmetadata:\n  author: example-org\n"
            '  version: "1.0"\nallowed-tools: Bash(git:*) Read'
        ),
        directory_name="api-design",
    )
    assert parsed.name == "api-design"
    assert parsed.description == "Design and review APIs."
    assert parsed.metadata == {"author": "example-org", "version": "1.0"}
    assert parsed.allowed_tools == "Bash(git:*) Read"
    assert parsed.prerequisites_note() is not None
    assert "grant" not in parsed.body
    assert parsed.body == "Instructions."


def test_rejects_missing_description_unsafe_tags_and_name_mismatch():
    with pytest.raises(SkillParseError) as missing:
        parse_skill_markdown(_document("name: api-design"), directory_name="api-design")
    assert missing.value.code == "missing-field"
    with pytest.raises(SkillParseError) as unsafe:
        parse_skill_markdown(
            _document(
                'name: api-design\ndescription: hi\nrun: !!python/object/apply:os.system ["echo pwned"]'
            ),
            directory_name="api-design",
        )
    assert unsafe.value.code == "unsafe-yaml"
    with pytest.raises(SkillParseError) as mismatch:
        parse_skill_markdown(
            _document("name: other-name\ndescription: mismatch"),
            directory_name="api-design",
        )
    assert mismatch.value.code == "name-mismatch"


def test_rejects_invalid_yaml_duplicate_keys_and_oversized_text():
    with pytest.raises(SkillParseError):
        parse_skill_markdown(
            "---\nname: [unterminated\n---\n", directory_name="api-design"
        )
    with pytest.raises(SkillParseError) as duplicate:
        parse_skill_markdown(
            _document("name: api-design\nname: api-design\ndescription: twice"),
            directory_name="api-design",
        )
    assert duplicate.value.code == "duplicate-key"
    with pytest.raises(SkillParseError) as huge:
        parse_skill_markdown(
            _document(
                "name: api-design\ndescription: ok", body="x" * (MAX_SKILL_BYTES + 1)
            ),
            directory_name="api-design",
        )
    assert huge.value.code == "skill-too-large"


def test_rejects_nul_and_preserves_utf8():
    with pytest.raises(SkillParseError):
        parse_skill_markdown(
            _document("name: api-design\ndescription: ok\x00"),
            directory_name="api-design",
        )
    parsed = parse_skill_markdown(
        _document("name: documentation\ndescription: café notes", body="naïve text"),
        directory_name="documentation",
    )
    assert "café" in parsed.description
    assert parsed.body == "naïve text"
