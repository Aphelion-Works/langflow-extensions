# lfx-custom-providers

Register any number of OpenAI-compatible Langflow providers. Milestone 2 is the registry and CLI. Milestone 3 adds a loopback-only visual manager.

Each provider gets an immutable id (`local.compat.<8 hex>`), an immutable canonical name (`Custom OpenAI <8 hex>`), and its own `LF_CUSTOM_<HEX>_BASE_URL` and `LF_CUSTOM_<HEX>_API_KEY` variables. Renaming changes only the display name. API keys are never written to the registry, the manifest, or an export.

```bash
langflow-providers add --name "Gravitee Gateway" --base-url http://127.0.0.1:8000/v1
langflow-providers list
langflow-providers rename local.compat.0123abcd --name "Gravitee Production"
langflow-providers export ./providers.json
langflow-providers import ./providers.json
langflow-providers build
langflow-providers install --desktop --wheel dist/lfx_custom_providers-*.whl
langflow-providers serve --host 127.0.0.1 --port 8765
```

`build` refuses an empty registry. The wheel version is `0.1.0+r.<hash>` so a changed registry is not a cached reinstall of the same version. `install` uses `--force-reinstall` and does not quit Langflow. Restart Desktop after installing.

The example base URL `http://127.0.0.1:8000/v1` is only a placeholder. Any http or https API root is accepted. A root that already ends in `/v1` is not doubled.

Embeddings are not advertised. Tool calling is off unless a future capability override turns it on. A provider that is down returns an empty model list and does not affect the others.
