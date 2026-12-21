"""Vendor brand icon for llama.cpp (not generic Lucide placeholders)."""

from __future__ import annotations

import json
from pathlib import Path

from lfx_llamacpp.branding import (
    LLAMACPP_BRAND_ICON,
    LLAMACPP_DEFAULT_BASE_URL,
    LLAMACPP_MARK_SVG,
    llamacpp_mark_svg_text,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "lfx_llamacpp"
CONTRIB_PKG = SRC / "contrib" / "langflow-desktop-icon"
CONTRIB_REPO = Path(__file__).resolve().parents[1] / "contrib" / "langflow-desktop-icon"
CONTRIB_PROVIDER_UI = (
    Path(__file__).resolve().parents[1] / "contrib" / "langflow-desktop-provider-ui"
)


def test_llamacpp_brand_icon_constant():
    assert LLAMACPP_BRAND_ICON == "LlamaCpp"


def test_extension_provider_uses_llamacpp_brand_icon():
    manifest = json.loads((SRC / "extension.json").read_text(encoding="utf-8"))
    provider = manifest["providers"][0]
    assert provider["metadata"]["icon"] == LLAMACPP_BRAND_ICON


def test_base_url_default_matches_branding_constant():
    manifest = json.loads((SRC / "extension.json").read_text(encoding="utf-8"))
    base_url_var = manifest["providers"][0]["metadata"]["variables"][0]
    assert base_url_var["variable_key"] == "LLAMACPP_BASE_URL"
    assert base_url_var.get("combobox") is True
    assert base_url_var["options"] == [LLAMACPP_DEFAULT_BASE_URL]
    assert (
        base_url_var["component_metadata"]["default_value"] == LLAMACPP_DEFAULT_BASE_URL
    )


def test_contrib_provider_ui_doc_exists():
    assert (CONTRIB_PROVIDER_UI / "README.md").is_file()
    text = (CONTRIB_PROVIDER_UI / "README.md").read_text(encoding="utf-8")
    assert LLAMACPP_DEFAULT_BASE_URL in text


def test_vendored_mark_is_valid_svg():
    text = llamacpp_mark_svg_text()
    assert text.strip().startswith("<svg")
    assert LLAMACPP_MARK_SVG in text or "viewBox" in text
    on_disk = SRC / "assets" / LLAMACPP_MARK_SVG
    assert on_disk.is_file()
    assert on_disk.read_text(encoding="utf-8") == text


def test_contrib_langflow_icon_drop_in_present():
    contrib = CONTRIB_REPO if CONTRIB_REPO.is_dir() else CONTRIB_PKG
    assert (contrib / "LlamaCpp.jsx").is_file()
    assert (contrib / "index.tsx").is_file()
    assert "LlamaCppIcon" in (contrib / "index.tsx").read_text(encoding="utf-8")
