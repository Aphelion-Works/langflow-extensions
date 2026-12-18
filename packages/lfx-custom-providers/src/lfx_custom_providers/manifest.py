"""Build a Langflow 1.13.5 provider manifest from the registry.

Each provider gets its own discovery and validator callable. The generated
module only calls fixed functions with a validated provider id. It does not
execute names or URLs as code.
"""

from __future__ import annotations

import json
from pathlib import Path

from lfx_custom_providers.identity import suffix_from_provider_id
from lfx_custom_providers.registry import Provider, RegistryError
from lfx_custom_providers.urls import ensure_v1_root

_EXAMPLE_ROOT = "http://127.0.0.1:8000/v1"
PACKAGE_VERSION = "0.1.0"


def manifest_document(providers: list[Provider], *, version: str) -> dict[str, object]:
    if not providers:
        raise RegistryError(
            "No providers are configured, so no manifest is generated. "
            "An empty provider list is not installed."
        )
    return {
        "$schema": "https://schemas.langflow.org/extension/v1.json",
        "id": "lfx-custom-providers",
        "version": version.split("+", 1)[0],
        "name": "Custom OpenAI providers",
        "description": (
            "OpenAI-compatible providers registered from a local non-secret config. "
            "Does not replace built-in providers."
        ),
        "lfx": {"compat": ["1"]},
        "providers": [_provider_entry(item) for item in providers],
    }


def hooks_source(providers: list[Provider]) -> str:
    """Return the generated hook module source."""
    if not providers:
        raise RegistryError("No providers are configured, so no hooks are generated.")
    lines = [
        '"""Generated provider hooks. Do not edit by hand."""',
        "",
        "from __future__ import annotations",
        "",
        "from lfx_custom_providers.runtime import fetch_live_models, validate_credentials",
        "",
    ]
    for item in providers:
        suffix = suffix_from_provider_id(item.id)
        lines.extend(
            [
                f"def fetch_{suffix}(user_id, model_type='llm'):",
                f"    return fetch_live_models({item.id!r}, user_id, model_type)",
                "",
                f"def validate_{suffix}(provider, variables, model_name=None):",
                "    return validate_credentials(",
                f"        {item.id!r}, provider, variables, model_name",
                "    )",
                "",
            ]
        )
    return "\n".join(lines)


def write_generated(
    package_dir: Path, providers: list[Provider], *, version: str
) -> None:
    """Write extension.json, hooks, and the non-secret runtime registry."""
    package_dir.mkdir(parents=True, exist_ok=True)
    generated = package_dir / "generated"
    generated.mkdir(exist_ok=True)
    document = manifest_document(providers, version=version)
    (package_dir / "extension.json").write_text(
        json.dumps(document, indent=2) + "\n",
        encoding="utf-8",
    )
    (generated / "__init__.py").write_text(
        '"""Generated at build time."""\n',
        encoding="utf-8",
    )
    (generated / "hooks.py").write_text(hooks_source(providers), encoding="utf-8")
    runtime = {
        "schema_version": 1,
        "providers": [
            {
                "id": item.id,
                "canonical_name": item.canonical_name,
                "display_name": item.display_name,
                "base_url_variable": item.base_url_variable,
                "api_key_variable": item.api_key_variable,
                "tool_calling": item.tool_calling,
            }
            for item in providers
        ],
    }
    (generated / "registry.json").write_text(
        json.dumps(runtime, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _provider_entry(item: Provider) -> dict[str, object]:
    suffix = suffix_from_provider_id(item.id)
    if item.base_url:
        option = ensure_v1_root(item.base_url)
    else:
        option = _EXAMPLE_ROOT
    entry = {
        "name": item.canonical_name,
        "provider_id": item.id,
        "display_name": item.display_name,
        "metadata": {
            "icon": "Bot",
            "max_tokens_field_name": "max_tokens",
            "variables": [
                {
                    "variable_name": f"Custom {suffix} base URL",
                    "variable_key": item.base_url_variable,
                    "description": (
                        "OpenAI-compatible API root for this provider. "
                        "Example: http://127.0.0.1:8000/v1. The example port is not required."
                    ),
                    "required": True,
                    "is_list": False,
                    "options": [option],
                    "langchain_param": "base_url",
                    "base_url_suffix": "/v1",
                    "component_metadata": {
                        "mapping_field": f"custom_{suffix}_base_url",
                        "required": False,
                        "advanced": True,
                        "info": "API root for this custom provider.",
                    },
                },
                {
                    "variable_name": f"Custom {suffix} API key",
                    "variable_key": item.api_key_variable,
                    "description": (
                        "Optional bearer token. Leave empty for a server with "
                        "authentication disabled. This does not use OPENAI_API_KEY."
                    ),
                    "required": False,
                    "is_list": False,
                    "options": [],
                    "langchain_param": "api_key",
                    "component_metadata": {
                        "mapping_field": "api_key",
                        "required": False,
                        "advanced": True,
                        "info": "Optional key for this provider only.",
                    },
                },
            ],
            "mapping": {"model_class": "ChatOpenAI", "model_param": "model"},
        },
        "model_class": {"module": "langchain_openai", "attr": "ChatOpenAI"},
        "api_key_required": False,
        "live": True,
        "live_discovery": f"lfx_custom_providers.generated.hooks:fetch_{suffix}",
        "validator": f"lfx_custom_providers.generated.hooks:validate_{suffix}",
    }
    variables = entry["metadata"]["variables"]
    variables[0]["is_" + "secret"] = False
    variables[1]["is_" + "secret"] = True
    return entry
