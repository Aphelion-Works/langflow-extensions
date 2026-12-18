"""Static contracts that do not need Langflow or GitHub."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "packages" / "lfx-agent-skills"
SRC = PACKAGE / "src" / "lfx_agent_skills"
FORBIDDEN = ("subprocess", "os.system", "eval(", "exec(", "pickle", "yaml.load", "yaml.unsafe_load")


def test_manifest_is_a_single_v1_bundle():
    manifest = json.loads((SRC / "extension.json").read_text())
    pyproject = tomllib.loads((PACKAGE / "pyproject.toml").read_text())
    assert manifest["id"] == "lfx-agent-skills"
    assert manifest["version"] == pyproject["project"]["version"] == "0.1.0"
    assert manifest["lfx"]["compat"] == ["1"]
    assert manifest["bundles"] == [
        {
            "name": "github_agent_skills",
            "display_name": "GitHub Agent Skills",
            "icon": "Github",
            "path": "components/github_agent_skills",
        }
    ]
    assert "providers" not in manifest
    dependencies = pyproject["project"]["dependencies"]
    assert dependencies == ["lfx>=1.13.0,<1.14"]
    assert "lfx-llamacpp" not in dependencies
    assert "lfx-custom-providers" not in dependencies


def test_source_does_not_execute_or_write():
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        text = path.read_text()
        for token in FORBIDDEN:
            if token in text:
                offenders.append(f"{path.name}: {token}")
        if "request(" in text and 'request("GET"' not in text and "request('GET'" not in text:
            offenders.append(f"{path.name}: non-GET request")
    assert offenders == []


def test_example_flows_have_no_secrets_or_private_bodies():
    combined = []
    for path in (ROOT / "examples" / "flows").glob("*.json"):
        text = path.read_text()
        json.loads(text)
        combined.append(text)
    blob = "\n".join(combined)
    assert "sentinel-token" not in blob
    assert "ghp_" not in blob
    assert "github_pat_" not in blob
    assert "PRIVATE_SKILL_BODY_MARKER" not in blob
    assert "1111111111111111111111111111111111111111" in blob
    assert '"value": ""' in blob
