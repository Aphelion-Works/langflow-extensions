"""Manifest and registry checks against lfx 1.13.5."""

from __future__ import annotations

import importlib.metadata
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from lfx.base.models.model_metadata import MODEL_PROVIDER_METADATA
from lfx.base.models.provider_registry import clear, provider_id_for
from lfx.extension.loader import load_extension
from lfx.extension.validate import validate_extension
from lfx_llamacpp.branding import LLAMACPP_BRAND_ICON, LLAMACPP_DEFAULT_BASE_URL

PACKAGE_DIR = Path(__file__).resolve().parents[1]
MANIFEST_DIR = PACKAGE_DIR / "src" / "lfx_llamacpp"
CANONICAL_NAME = "llama.cpp"
PROVIDER_ID = "local.llamacpp"


@pytest.fixture(autouse=True)
def _clear_provider_registry():
    clear()
    yield
    clear()


def test_target_lfx_and_langchain_versions() -> None:
    assert importlib.metadata.version("lfx") == "1.13.5"
    assert importlib.metadata.version("langchain-openai") == "1.4.1"


def test_manifest_is_a_provider_only_extension() -> None:
    report = validate_extension(MANIFEST_DIR)
    assert report.ok, [error.message for error in report.errors.errors]
    assert report.manifest is not None
    assert report.manifest.bundles == []
    assert len(report.manifest.providers) == 1
    provider = report.manifest.providers[0]
    assert provider.name == CANONICAL_NAME
    assert provider.provider_id == PROVIDER_ID
    assert provider.display_name == CANONICAL_NAME
    assert provider.live is True
    assert provider.api_key_required is False
    assert provider.embedding is None
    assert provider.model_class is not None
    assert provider.model_class.module == "langchain_openai"
    assert provider.model_class.attr == "ChatOpenAI"
    assert (
        provider.live_discovery == "lfx_llamacpp.discovery:fetch_live_llamacpp_models"
    )
    assert provider.validator == "lfx_llamacpp.discovery:validate_llamacpp_credentials"
    assert provider.name not in {"OpenAI", "OpenAI Compatible", "M0 Compat Spike"}
    variables = provider.metadata["variables"]
    variable_keys = [variable["variable_key"] for variable in variables]
    assert variable_keys == ["LLAMACPP_BASE_URL", "LLAMACPP_API_KEY"]
    base_url_var = variables[0]
    assert base_url_var["variable_key"] == "LLAMACPP_BASE_URL"
    assert base_url_var.get("combobox") is True
    assert base_url_var["options"] == [LLAMACPP_DEFAULT_BASE_URL]
    assert "OPENAI_API_KEY" not in variable_keys
    assert provider.metadata["icon"] == LLAMACPP_BRAND_ICON


def _lfx_executable() -> Path:
    beside_python = Path(sys.executable).with_name("lfx")
    if beside_python.is_file():
        return beside_python
    import lfx

    # site-packages/lfx/__init__.py -> <venv>/bin/lfx
    candidate = Path(lfx.__file__).resolve().parents[4] / "bin" / "lfx"
    if candidate.is_file():
        return candidate
    message = "lfx executable was not found next to this interpreter"
    raise FileNotFoundError(message)


def test_cli_validate() -> None:
    lfx_bin = _lfx_executable()
    completed = subprocess.run(
        [str(lfx_bin), "extension", "validate", str(MANIFEST_DIR), "--format", "json"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["ok"] is True
    provider = payload["manifest"]["providers"][0]
    assert provider["provider_id"] == PROVIDER_ID
    assert provider["name"] == CANONICAL_NAME


def test_load_registers_stable_identity() -> None:
    result = load_extension(MANIFEST_DIR)
    assert result.ok, [error.message for error in result.errors]
    assert result.warnings == []
    assert result.bundle is None
    metadata = MODEL_PROVIDER_METADATA[CANONICAL_NAME]
    assert metadata["provider_id"] == PROVIDER_ID
    assert metadata["display_name"] == CANONICAL_NAME
    assert provider_id_for(CANONICAL_NAME) == PROVIDER_ID
    assert provider_id_for(PROVIDER_ID) == PROVIDER_ID
    assert MODEL_PROVIDER_METADATA["OpenAI"]["provider_id"] == "openai"
    assert MODEL_PROVIDER_METADATA["Ollama"]["provider_id"] != PROVIDER_ID

    import lfx

    compatible = Path(lfx.__file__).resolve().parents[1] / "lfx_openai_compatible"
    if (compatible / "extension.json").is_file():
        compatible_result = load_extension(compatible)
        assert compatible_result.ok, [
            error.message for error in compatible_result.errors
        ]
        assert (
            MODEL_PROVIDER_METADATA["OpenAI Compatible"]["provider_id"] != PROVIDER_ID
        )
        assert MODEL_PROVIDER_METADATA[CANONICAL_NAME]["provider_id"] == PROVIDER_ID


def test_source_and_wheel_contain_no_secret_material(tmp_path: Path) -> None:
    secret_markers = ("sk-", "ghp_", "github_pat_", "xoxb-", "AKIA")
    for path in MANIFEST_DIR.rglob("*"):
        if path.suffix not in {".py", ".json"}:
            continue
        text = path.read_text(encoding="utf-8")
        for marker in secret_markers:
            assert marker not in text

    env = os.environ.copy()
    env.pop("PIP_INDEX_URL", None)
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--no-isolation",
            "--outdir",
            str(tmp_path),
        ],
        cwd=PACKAGE_DIR,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert completed.returncode == 0, completed.stderr
    wheel = next(tmp_path.glob("lfx_llamacpp-0.1.0-*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("lfx_llamacpp/extension.json"))
        entry_points = archive.read(
            next(name for name in names if name.endswith("entry_points.txt"))
        ).decode()
    assert manifest["providers"][0]["provider_id"] == PROVIDER_ID
    assert "lfx-llamacpp = lfx_llamacpp" in entry_points
    assert not any(name.endswith(".env") for name in names)
