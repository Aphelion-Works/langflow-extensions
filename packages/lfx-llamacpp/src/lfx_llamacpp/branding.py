"""Langflow Desktop icon keys for the llama.cpp provider (see frontend lazyIconsMapping).

Use ``LLAMACPP_BRAND_ICON`` for provider ``metadata.icon`` in ``extension.json``,
for per-model ``icon`` in live discovery, and for any future bundle components.

Langflow 1.13.5 resolves icon names through ``getNodeIcon`` (custom lazy-loaded SVGs,
then Lucide). There is no built-in ``LlamaCpp`` entry yet; ``contrib/langflow-desktop-icon/``
ships the MIT-licensed mark and registration snippet for a Langflow frontend add.
Until that mapping exists in the Desktop bundle, the UI shows an empty glyph while
the API still carries ``icon: "LlamaCpp"``.
"""

from __future__ import annotations

from importlib import resources

# PascalCase key aligned with built-in provider icons (Ollama, vLLM, LMStudio).
LLAMACPP_BRAND_ICON = "LlamaCpp"

# Vendored from ggml-org/llama.cpp ui/lib/ui/static/favicon.svg (MIT). See assets/ATTRIBUTION.md.
LLAMACPP_MARK_SVG = "llamacpp-mark.svg"


def llamacpp_mark_svg_text() -> str:
    """Return the embedded llama.cpp mark as SVG XML (for docs, tests, and Langflow icon scaffolding)."""
    return (
        resources.files(__package__)
        .joinpath("assets", LLAMACPP_MARK_SVG)
        .read_text(encoding="utf-8")
    )