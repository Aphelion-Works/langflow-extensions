import pytest
from lfx_agent_skills.errors import SkillParseError
from lfx_agent_skills.parser import MAX_FRONTMATTER_BYTES, parse_skill_markdown


def _doc(front: str, body: str = "Body.") -> str:
    return f"---\n{front}\n---\n{body}\n"


def test_frontmatter_structure_and_field_validation():
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown("---\nname: api\n", directory_name="api")
    assert exc.value.code == "invalid-frontmatter"
    huge = "x" * (MAX_FRONTMATTER_BYTES + 1)
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(_doc(huge), directory_name="api")
    assert exc.value.code == "frontmatter-too-large"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: api\ndescription: ok\nextra: trailing"), directory_name="api"
        )
    assert exc.value.code == "unsupported-field"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: api\ndescription: ok\nunexpected: field"), directory_name="api"
        )
    assert exc.value.code == "unsupported-field"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(_doc("name: BAD\ndescription: ok"), directory_name="api")
    assert exc.value.code == "invalid-name"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: BAD-UPPER\ndescription: ok"), directory_name="api"
        )
    assert exc.value.code == "invalid-name"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: api\ndescription: ok\ncompatibility: " + ("x" * 501)),
            directory_name="api",
        )
    assert exc.value.code == "invalid-compatibility"


def test_metadata_nested_maps_and_block_scalars():
    parsed = parse_skill_markdown(
        _doc(
            "name: api\ndescription: ok\nmetadata:\n  tier: gold\nlicense: MIT\n"
            "compatibility: |\n  Needs Python 3.\nallowed-tools: Read"
        ),
        directory_name="api",
    )
    assert parsed.metadata == {"tier": "gold"}
    assert "Python" in str(parsed.compatibility)
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: api\ndescription: ok\nmetadata: not-a-map"),
            directory_name="api",
        )
    assert exc.value.code == "invalid-metadata"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: api\ndescription: ok\nmetadata:\n  tier: " + ("x" * 300)),
            directory_name="api",
        )
    assert exc.value.code == "invalid-metadata"


def test_scalar_and_indentation_rules():
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(_doc("name: api\tdescription: ok"), directory_name="api")
    assert exc.value.code == "invalid-frontmatter"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(
            _doc("name: api\ndescription:\n- list"), directory_name="api"
        )
    assert exc.value.code == "unsafe-yaml"
    with pytest.raises(SkillParseError) as exc:
        parse_skill_markdown(_doc('name: "unclosed'), directory_name="api")
    assert exc.value.code == "invalid-frontmatter"
    parsed = parse_skill_markdown(
        _doc("name: api\ndescription: café"), directory_name="api"
    )
    assert parsed.description == "café"
