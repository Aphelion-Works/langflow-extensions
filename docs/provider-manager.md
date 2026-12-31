# Providers page

**Updated:** 31 December 2026, Europe/London.  
**Target:** Aphelion-Works/langflow `main` (`lfx` 1.14.1).

The **Providers** page is a small local web UI for `lfx-custom-providers`. It edits a non-secret registry, then **Save** builds a wheel and installs it into the Langflow Desktop Python environment. It does not run model inference and does not store API keys in the registry or on disk.

## Start and stop

Start the UI with the Desktop venv’s `langflow-providers` command:

```bash
/Users/ricardo.work/.langflow/.langflow-venv/bin/langflow-providers serve --host 127.0.0.1 --port 8765
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in a browser on this machine. The server listens on `127.0.0.1` only.

Press **Ctrl+C** in that terminal to stop. You should see `Stopped.` on stderr and no traceback. The command exits with status 0.

## Add a custom provider

1. Open **Add** in the nav (or use **Add provider** from the home page flow).
2. Enter a **display name** (the label you want in Langflow).
3. Choose a **protocol**. **OpenAI-compatible** uses `/v1/chat/completions`. **Claude-compatible** uses `/v1/messages` and sends `anthropic-version` (default credential header `x-api-key`).
4. Optionally enter a **base URL** (API root, for example `http://127.0.0.1:8000/v1`). Placeholder URLs in examples are not live services; they will not answer a real chat or models request until you point at your own endpoint.
5. Optionally enter an **auth header name**. For OpenAI-compatible providers, blank means `Authorization: Bearer <secret>`. For Claude-compatible providers, blank means `x-api-key`. Other header names send the raw secret without a `Bearer` prefix.

The registry stores only names and variable **keys**, never the secret. After you add a provider, the UI shows its stable id and two credential keys:

- `LF_CUSTOM_<HEX>_BASE_URL` for the base URL
- `LF_CUSTOM_<HEX>_API_KEY` for the secret

Set the secret in **Langflow Desktop credentials** for that key, or export it in your shell as an environment variable with exactly that name before you run flows. The Providers page and registry files never contain the secret value.

## Save (build and install)

When your registry looks right, use **Save** in the nav (or **Save to Desktop** on the provider list).

1. Confirm the short prompt. Save does not quit Langflow Desktop.
2. Save flushes the registry, builds `lfx-custom-providers` from that registry, and runs `pip install --no-deps --force-reinstall` into `/Users/ricardo.work/.langflow/.langflow-venv`.

Restart Langflow Desktop after a successful Save so new or changed providers load.

## What you see in Desktop after Save

After restart, each registered provider appears in Langflow’s model provider list under its **display name**, with a stable internal id and canonical name such as `Custom OpenAI 0123abcd`. In the provider or model settings for that entry, set:

- The **base URL** variable (`LF_CUSTOM_<HEX>_BASE_URL`) to your real API root.
- The **API key** variable (`LF_CUSTOM_<HEX>_API_KEY`) to your secret (unless the server allows anonymous access).

If you only saved example or fictional base URLs from docs or samples, model discovery and chat will fail until you replace them with a reachable endpoint. Example hostnames and ports are documentation placeholders; they do not imply a working backend on your machine.

## Edit a provider

Open **Edit** on a row. You can change the **display name**, **protocol**, **base URL** stored in the registry, and **auth header name**. The provider id, canonical name, and `LF_CUSTOM_<HEX>_*` variable keys stay the same so saved flows keep working.

Editing the registry alone does not update Desktop. Use **Save** again, then restart Desktop, for changes to take effect.

## Remove a provider

Open **Remove**, read the warning, and confirm. The provider row is deleted from the registry. Langflow credential variables you already created are **not** deleted automatically; clean them up in Desktop if you no longer need them.

Removal does not uninstall the wheel from the venv. Run **Save** after edits if you want the installed extension to match the registry.

## Export, import, and diagnostics

- **Import** adds providers from a JSON file without secrets. Duplicate ids are refused.
- **Diagnostics** shows the registry path, Desktop Python path, installed package version, and whether a restart is recommended after registry changes.
- Export links on the diagnostics page write the same non-secret JSON as `langflow-providers export`.

## Rollback

Before each build, the previous wheel in the registry directory (`~/.langflow/custom-providers/dist/` for the manager, or `packages/lfx-custom-providers/dist/` for a CLI build with the default outdir) is moved to `dist/rollback/`. To roll back, reinstall an older wheel from there with:

```bash
/Users/ricardo.work/.langflow/.langflow-venv/bin/python -m pip install --no-deps --force-reinstall /path/to/lfx_custom_providers-*.whl
```

## CLI equivalent

The same registry is available at `~/.langflow/custom-providers/registry.json`. You can use `langflow-providers add`, `build`, and `install` from the CLI instead of the Providers page; see `packages/lfx-custom-providers/README.md` and `examples/providers.example.json` for field names and a fictional auth header example.