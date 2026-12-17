# Milestone 0 compatibility

**Updated:** 17 December 2026, 11:50 Europe/London.
**Spec:** `docs/Langflow_Extensions_Project_Brief.md` (revision 1.0, 17 December 2026). SHA-256 `351ad4a7848d6d87c9935a2c79b8970913bfaacab0ffa9bbbd7e4d45326630fc`.
**Installed-app evidence:** read-only Mac inspection recorded in the project notes on 17 December 2026 (Europe/London). Versions below that are labeled as installed were copied from those notes. Nothing in this update was taken from the running Desktop process on this Linux VM.
**Result:** Milestone 0 is not passed. The installed version is now known and the matching upstream tag was inspected. A provider package was not scaffolded, `lfx extension validate` was not run, and an extension was not installed into the Desktop app. Milestone 1 is not allowed to start.

## Installed application

These values are the Mac inspection. `~/Downloads/Langflow_1.13.1_aarch64.dmg` was recorded as present and was not the installed app.

| Item | Observed value |
|---|---|
| Install path | `/Applications/Langflow .app` (the space before `.app` is part of the name) |
| Bundle id | `com.LangflowDesktop` |
| `CFBundleName` | `IBM Langflow Desktop` |
| Executable | `/Applications/Langflow .app/Contents/MacOS/Langflow ` (Mach-O arm64; the filename has a trailing space) |
| `CFBundleShortVersionString` | `1.13.5` |
| `CFBundleVersion` | `20261202.3731` |
| Bundled wheels in `Contents/Resources/resources/` | `langflow` 1.13.5, `langflow-base` 1.13.5, `lfx` 1.13.5 |
| Wheel `Requires-Python` | `<3.15,>=3.10` for all three |
| `langflow-base` dependency | `Requires-Dist: lfx[sqlite]==1.13.5` |
| Python tree inside the .app | `Contents/Resources/resources/python/`. `PY_VERSION` `"3.13.14"`. `python.exe` and `python313.dll` are Windows x86-64 (`PE32+`). `Lib/site-packages` contains pip 26.2.2 only. No macOS Python interpreter, framework, or `.dylib` was found in the .app. |
| Desktop runtime venv | `~/.langflow/.langflow-venv`. Python `3.13.18` (`cpython-3.13.18-macos-aarch64-none`), uv `0.11.29`. |
| Packages in that venv | `langflow` 1.13.5, `langflow-base` 1.13.5, `lfx` 1.13.5, `langchain-openai` 1.4.1 |
| Bundled `constraints.txt` | Pins `langchain-openai==1.4.1` (comment: via `langchain-azure-ai` and `lfx-azure`). No `langflow==` or `lfx==` pin. |
| `langchain-openai` wheel inside the .app | Not found. The three core `METADATA` files do not declare a `Requires-Dist` on `langchain-openai`. |

The Python that has the installed Langflow packages is the macOS venv interpreter at `/Users/ricardo.martins/.langflow/.langflow-venv/bin/python3`. The notes do not record a `requirements.txt` under `~/.langflow/data/`.

## Matching upstream tag

Tag `v1.13.5` commit `9988cd26c369ba4522174c670e7a0edaaa9cf393` (tree `4a43b36e41dc0bb7a2e68411219bbc0fd1785766`). Files below were read at that tag. This is the Langflow release that matches `CFBundleShortVersionString` 1.13.5. It is not a claim that the wheels inside the .app were byte-compared with the GitHub release assets.

**OpenAI-compatible package at that tag** (`src/bundles/openai-compatible/`):

- Distribution `lfx-openai-compatible` `0.2.0`.
- `requires-python = ">=3.10,<3.15"`.
- Dependencies: `lfx>=1.13.0.dev0,<2.0.0`, `langchain-openai>=1.1.6`, `httpx>=0.24.0,<1.0.0`.
- Entry point: `[project.entry-points."langflow.extensions"]` with `lfx-openai-compatible = "lfx_openai_compatible"`.
- `extension.json` declares one provider, `name` `"OpenAI Compatible"`. That manifest does not set `provider_id` or `display_name`. It sets `api_key_required` false, `live` true, `model_class` `langchain_openai:ChatOpenAI`, variable key `OPENAI_COMPATIBLE_API_KEY` (`is_secret` true, `required` false), and variable key `OPENAI_COMPATIBLE_BASE_URL` (`langchain_param` `base_url`, `base_url_suffix` `/v1`).
- The package comment says live discovery uses an SSRF-safe HTTP client. That client was not executed.

The installed venv's `langchain-openai` 1.4.1 is inside the tag's `>=1.1.6` floor. The installed `lfx` 1.13.5 is inside `lfx>=1.13.0.dev0,<2.0.0`. The venv Python 3.13.18 is inside both the wheel `Requires-Python` `<3.15,>=3.10` and this package's `>=3.10,<3.15`.

**Provider manifest model at that tag** (`src/lfx/src/lfx/extension/manifest.py`, `ProviderManifestEntry`, `extra="forbid"`):

- `name`: required canonical provider name.
- `provider_id`: optional. Pattern `^[a-z0-9][a-z0-9._-]*$`. The field text says to omit it only for legacy manifests, in which case Langflow derives an id from `name`.
- `display_name`: optional. The field text says changing it does not change `provider_id` or saved-flow identity.
- `aliases`: optional legacy names for resolving the stable identity.
- `metadata`: required, and `metadata.mapping.model_class` must be non-empty.
- Optional `model_class` (`module`, `attr`, optional `install_hint`), `embedding`, `api_key_required` (default true), `live`, `conditional_live` (mutually exclusive with `live`), `live_discovery`, `validator`, and `catalog_loader` as `module:attr` strings.
- Credential variable keys recognized on a `base_url` variable: `variable_name`, `variable_key`, `description`, `required`, `is_secret`, `is_list`, `options`, `langchain_param`, `base_url_suffix`, `component_metadata`, `combobox`, `header_name`, `is_header`.

The manifest document shipped in that tag (`docs/docs/Lfx/extensions-manifest.mdx`) says a provider-only extension omits `bundles` and lists `providers`, and it repeats the `display_name` / `provider_id` split. The same tag's Desktop dependency document (`docs/versioned_docs/version-1.13.0/Develop/install-custom-dependencies.mdx`) says macOS custom dependencies go in `/Users/USER/.langflow/data/requirements.txt` as `DEPENDENCY==VERSION`, applied on restart. That page's example is a pinned package name. It does not describe a local wheel path. The Mac notes do not say whether that file exists or what it contains.

## Checks run

1. Read the Mac inspection notes in full.
2. Read tag `v1.13.5` at commit `9988cd26c369ba4522174c670e7a0edaaa9cf393`: the OpenAI-compatible `pyproject.toml` and `extension.json`, `lfx.extension.manifest.ProviderManifestEntry`, the manifest document in that tree, and the versioned Desktop dependency document.
3. Earlier on this VM (17 December 2026, 11:41 Europe/London): no `langflow` or `lfx` module, no Desktop data directory. That VM check did not change. This VM is still not the Mac.

Not run:

- `lfx extension validate` or `lfx extension list` against `lfx` 1.13.5
- building or loading a provider-only extension
- reading or editing `~/.langflow/data/requirements.txt` on the Mac
- a Desktop restart, provider picker, saved-flow rename, or export/import
- a byte comparison of the bundled wheels with the GitHub `v1.13.5` release assets

## Milestone 0 acceptance

Section 11 of the brief is the Milestone 0 proof. Section 9 AC-01 through AC-10 were not run.

| Criterion | Result | Evidence |
|---|---|---|
| Obtain the Desktop, backend, LFX, and Python versions | Pass | Mac notes: Desktop `1.13.5` (`CFBundleVersion` `20261202.3731`); bundled and venv `langflow`, `langflow-base`, and `lfx` `1.13.5`; venv Python `3.13.18`; venv `langchain-openai` `1.4.1`. |
| Inspect the matching upstream tag | Pass | Tag `v1.13.5`, commit `9988cd26c369ba4522174c670e7a0edaaa9cf393`. Provider manifest, entry point, and Desktop dependency doc read at that commit. |
| Scaffold one provider-only extension | Not started | No package was added. Milestone 1 packages were not started either. |
| Manifest validation and entry-point load on `lfx` 1.13.5 | Not started | `lfx` 1.13.5 was not executed here. The tag's OpenAI-compatible package declares the `langflow.extensions` entry point. |
| Verify an extension install on the user's Desktop | Blocked | The app install was observed. The notes do not include `requirements.txt`, a local-wheel install, or an extension appearing after restart. |
| Stable `provider_id` and separate `display_name` in the target release | Pass for the source contract | `ProviderManifestEntry` at tag `v1.13.5` has both fields, and the tag's manifest doc says a `display_name` change leaves `provider_id` and saved-flow identity unchanged. The shipped OpenAI Compatible manifest at that tag sets neither field. No Desktop selector or saved flow was exercised. |
| Record evidence and blockers | Pass | This file. |

Section 4.2 questions:

| Question | Result |
|---|---|
| Exact Desktop, backend, `lfx`, `langchain-openai`, and Python versions | Pass. Table above. The .app's own Python is Windows x86-64 CPython 3.13.14 and is not the venv that holds the packages. |
| Provider-only manifests, independent names, and `display_name` in selectors | Source contract at `v1.13.5` describes provider-only manifests and `display_name`. Selector rendering on the installed Desktop was not tested. |
| Manifest fields, credential keys, and lazy-discovery signatures for that release | Recorded from `ProviderManifestEntry` at tag `v1.13.5`. Not confirmed with `lfx extension validate` on the installed `lfx`. |
| Desktop install and replacement of a local or private wheel | Blocked. The `v1.13.5` doc shows `DEPENDENCY==VERSION` in `~/.langflow/data/requirements.txt` and a restart. The Mac notes do not include that file. A local wheel path is not in that doc and was not tested. |
| Credential binding for authenticated and unauthenticated endpoints | Not run. The tag's OpenAI Compatible manifest marks the API key optional and `api_key_required` false. |
| Exported flow keeps canonical identity after a display-name rename | Not run. The `v1.13.5` field text says a `display_name` change does not change `provider_id` or saved-flow identity. `name` is the canonical name. |
| Local or private endpoints under the target SSRF policy | Not run. The tag's package comment describes an SSRF-safe discovery client. |

## Still blocked

- No provider-only extension has been validated or loaded with the installed `lfx` 1.13.5.
- The Mac `requirements.txt` was not part of the inspection, so the Desktop install path is documented for `v1.13.5` and unverified on this install. Local-wheel replacement is unverified.
- `display_name` rendering and a saved-flow rename were not run on the Desktop.
- The .app does not contain a macOS Python. Any later install check has to target the runtime venv the notes already recorded, after the Desktop dependency file is read on the Mac.

Milestone 1 is not allowed to start. The brief's exit gate is a verified extension registration and installation path for this Desktop version, or a user decision to proceed past a blocker. The version and the tag contract are known. The install path is not verified.

## Sources

- Mac inspection notes, 17 December 2026 (Europe/London)
- https://github.com/langflow-ai/langflow/commit/9988cd26c369ba4522174c670e7a0edaaa9cf393
- `src/bundles/openai-compatible/pyproject.toml` at tag `v1.13.5`
- `src/bundles/openai-compatible/src/lfx_openai_compatible/extension.json` at tag `v1.13.5`
- `src/lfx/src/lfx/extension/manifest.py` at tag `v1.13.5`
- `docs/docs/Lfx/extensions-manifest.mdx` at tag `v1.13.5`
- `docs/versioned_docs/version-1.13.0/Develop/install-custom-dependencies.mdx` at tag `v1.13.5`
