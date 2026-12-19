from lfx_agent_skills.component_support import _redact, _value
from lfx_agent_skills.redaction import fingerprint, redact
from lfx_agent_skills.resource_policy import depth_under_root, normalize_skill_id


def test_redact_replaces_secrets():
    assert redact("prefix secret suffix", ["secret"]) == "prefix [REDACTED] suffix"
    assert fingerprint(None) == "public"
    assert _redact("token abc", "abc") == "token [REDACTED]"
    assert _value(object(), "missing") is None


def test_resource_policy_depth_and_skill_id_normalization():
    assert depth_under_root("skills/api-design", "skills") == 1
    assert (
        normalize_skill_id("skills/api-design/SKILL.md", "skills")
        == "skills/api-design"
    )
