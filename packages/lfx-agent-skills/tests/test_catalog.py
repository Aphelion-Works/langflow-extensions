import pytest
from lfx_agent_skills.catalog import (
    catalog_entry,
    parse_skill_file,
    select_skill_paths,
)
from lfx_agent_skills.config import DEFAULT_EXTENSIONS, Endpoint, SkillSource
from lfx_agent_skills.errors import SkillParseError
from lfx_agent_skills.parser import parse_skill_markdown


def _source(**overrides):
    defaults = dict(
        git_host="github",
        endpoint=Endpoint(host="api.github.com", port=443, https=True),
        owner="org",
        repo="repo",
        requested_ref="main",
        skills_root="skills",
        token=None,
        timeout_seconds=15.0,
        ttl_seconds=300,
        refresh=False,
        allow_stale=False,
        invalidate_cache=False,
        max_resource_bytes=131072,
        allowed_extensions=DEFAULT_EXTENSIONS,
        max_skills=50,
        max_tree_entries=5000,
        max_depth=2,
    )
    defaults.update(overrides)
    return SkillSource(**defaults)


def test_select_skill_paths_rejects_non_list_tree():
    source = _source()
    kept, skipped, truncated = select_skill_paths({"tree": "not-a-list"}, source)
    assert kept == []
    assert truncated is True
    assert skipped[0]["reason"] == "GitHub tree was empty."


def test_select_skill_paths_filters_submodules_symlinks_and_limits():
    source = _source(max_skills=3, max_depth=1, max_tree_entries=50)
    tree = {
        "truncated": False,
        "tree": [
            {"path": "skills/a/SKILL.md", "mode": "100644", "type": "blob"},
            {"path": "skills/vendor", "mode": "160000", "type": "commit"},
            {"path": "skills/vendor/SKILL.md", "mode": "100644", "type": "blob"},
            {"path": "skills/b/SKILL.md", "mode": "100644", "type": "blob"},
            {"path": "skills/link", "mode": "120000", "type": "symlink"},
            {"path": "skills/link/SKILL.md", "mode": "100644", "type": "blob"},
            {"path": "skills/nested/deep/SKILL.md", "mode": "100644", "type": "blob"},
            {"path": "skills/a/nested/SKILL.md", "mode": "100644", "type": "blob"},
            {
                "path": "outside/skills/ignored/SKILL.md",
                "mode": "100644",
                "type": "blob",
            },
            "not-a-dict",
        ],
    }
    kept, skipped, truncated = select_skill_paths(tree, source)
    assert kept[0] == "skills/a/SKILL.md"
    assert truncated is True
    reasons = {item["reason"] for item in skipped}
    assert "Skipped a submodule; submodules are not followed." in reasons
    assert any("symlink" in reason for reason in reasons)
    assert any("traversal limit" in item for item in reasons)


def test_parse_skill_file_and_catalog_entry():
    parsed = parse_skill_markdown(
        "---\nname: api-design\ndescription: Approved API skill.\n---\nBody.\n",
        directory_name="api-design",
    )
    entry = catalog_entry("skills/api-design/SKILL.md", parsed)
    assert entry["id"] == "skills/api-design"
    assert entry["name"] == "api-design"
    with pytest.raises(SkillParseError):
        parse_skill_file("skills/api-design/SKILL.md", b"\xff\xfe", repo="repo")
    with pytest.raises(SkillParseError):
        parse_skill_file(
            "skills/api-design/SKILL.md",
            b"---\nname: api-design\ndescription: x\x00\n---\n",
            repo="repo",
        )
