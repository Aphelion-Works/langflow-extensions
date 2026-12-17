# Milestone 0 compatibility

**Updated:** 17 December 2026, 12:04 Europe/London.
**Spec:** `docs/Langflow_Extensions_Project_Brief.md` (revision 1.0, 17 December 2026). SHA-256 `351ad4a7848d6d87c9935a2c79b8970913bfaacab0ffa9bbbd7e4d45326630fc`.
**Installed-app evidence:** read-only Mac inspection and the later venv install, both recorded in the project notes on 17 December 2026 (Europe/London). The running IBM Langflow Desktop process was not quit. This file does not record a UI check.
**Result:** The version, the `v1.13.5` tag, the provider-only spike, and the Desktop venv install are checked. Manifest validation and entry-point loading passed on Linux, and the same wheel then installed and loaded in `~/.langflow/.langflow-venv`. Desktop UI confirmation is pending. Milestone 1 has not been started.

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
3. Earlier on this VM (17 December 2026, 11:41 Europe/London): no `langflow` or `lfx` module and no Desktop data directory. This VM is still not the Mac.
4. Created a Linux CPython 3.13.18 virtual environment and installed `lfx==1.13.5`, `langflow==1.13.5`, `langflow-base==1.13.5`, and `langchain-openai==1.4.1` from `requirements-m0.txt`. Interpreter: `3.13.18 (main, Dec 15 2026, 20:42:28) [Clang 23.1.3 ]`. The Mac notes record a different build of 3.13.18 (`Nov 11 2026`) at `cpython-3.13.18-macos-aarch64-none`.
5. Scaffolded `packages/lfx-m0-spike` and built `packages/lfx-m0-spike/dist/lfx_m0_spike-0.1.0-py3-none-any.whl` (SHA-256 `9ab46797127c9465843ce52d2cc0323546ccebbfee1848de38ac0e48bcdb23fc`).
6. Ran `.venv/bin/python -m pytest packages/lfx-m0-spike/tests -q`. Result: 6 passed in 7.13s.
7. On the Mac, 17 December 2026 (Europe/London), installed the committed wheel from branch `cursor/milestone-0-compatibility-4f49` into the Desktop venv. Exit code 0. The same interpreter then loaded the entry point. IBM Langflow Desktop was not quit or restarted.

Not run:

- reading or editing `~/.langflow/data/requirements.txt` on the Mac
- a Desktop restart, provider picker, saved-flow rename, or export/import
- a byte comparison of the bundled Desktop wheels with the GitHub `v1.13.5` release assets

## Milestone 0 acceptance

Section 11 of the brief is the Milestone 0 proof. Section 9 AC-01 through AC-10 were not run.

| Criterion | Result | Evidence |
|---|---|---|
| Obtain the Desktop, backend, LFX, and Python versions | Pass | Mac notes: Desktop `1.13.5` (`CFBundleVersion` `20261202.3731`); bundled and venv `langflow`, `langflow-base`, and `lfx` `1.13.5`; venv Python `3.13.18`; venv `langchain-openai` `1.4.1`. |
| Inspect the matching upstream tag | Pass | Tag `v1.13.5`, commit `9988cd26c369ba4522174c670e7a0edaaa9cf393`. Provider manifest, entry point, and Desktop dependency doc read at that commit. |
| Scaffold one provider-only extension | Pass | `packages/lfx-m0-spike`. One provider, `name` `M0 Compat Spike`, `provider_id` `local.m0.spike`, `display_name` `M0 Display Label`. No llama.cpp package. |
| Manifest validation and entry-point load on `lfx` 1.13.5 | Pass in the Linux test environment | `lfx extension validate` returned ok. After installing the wheel with that environment's pip, `langflow.extensions` resolved `lfx-m0-spike = lfx_m0_spike`, and `discover_installed_extensions` found the provider-only manifest. This was not the Desktop venv. |
| Install the spike wheel into the Desktop venv | Pass | Exit 0 from `/Users/ricardo.martins/.langflow/.langflow-venv/bin/python3 -m pip install` of `lfx_m0_spike-0.1.0-py3-none-any.whl`. `Successfully installed lfx-m0-spike-0.1.0`. `lfx` stayed 1.13.5, `langflow` stayed 1.13.5, `langchain-openai` stayed 1.4.1. The same interpreter then reported entry point `lfx-m0-spike = lfx_m0_spike`, `discovery_error_count` 0, `discovered_match_count` 1, `provider_id` `local.m0.spike`, `display_name` `M0 Display Label`, `manifest_check` ok. |
| Confirm the provider in the Desktop UI | Pending | IBM Langflow Desktop was not quit or restarted. UI confirmation is pending on Ricardo. This check is not passed. |
| Stable `provider_id` and separate `display_name` on the 1.13.5 API | Pass in the Linux test environment and on the Desktop venv discovery | The spike manifest sets both. `load_extension` stored `provider_id` `local.m0.spike` and `display_name` `M0 Display Label` under canonical name `M0 Compat Spike`. A display-name-only edit kept the same `name` and `provider_id`. The Desktop venv discovery reported the same three strings. The Desktop selector was not exercised. |
| Record evidence and blockers | Pass | This file. |

Section 4.2 questions:

| Question | Result |
|---|---|
| Exact Desktop, backend, `lfx`, `langchain-openai`, and Python versions | Pass. Table above. The .app's own Python is Windows x86-64 CPython 3.13.14 and is not the venv that holds the packages. |
| Provider-only manifests, independent names, and `display_name` in selectors | The spike loaded as a provider-only extension on lfx 1.13.5, with `name`, `provider_id`, and `display_name` set to different strings. Selector rendering on the installed Desktop was not tested. |
| Manifest fields, credential keys, and lazy-discovery signatures for that release | Recorded from `ProviderManifestEntry` at tag `v1.13.5`. The spike manifest passed `lfx extension validate` on lfx 1.13.5. It sets no live-discovery callable. |
| Desktop install and replacement of a local or private wheel | Pass for pip install of this wheel into `~/.langflow/.langflow-venv`. The `v1.13.5` doc shows `DEPENDENCY==VERSION` in `~/.langflow/data/requirements.txt` and a restart. That file was not read or edited, and the app was not restarted. |
| Credential binding for authenticated and unauthenticated endpoints | Not run. The spike sets `api_key_required` false and declares no credential variable. No request was sent. |
| Exported flow keeps canonical identity after a display-name rename | Not run on an exported flow. On the lfx 1.13.5 registry, changing only `display_name` kept `name` `M0 Compat Spike` and `provider_id` `local.m0.spike`. The registry comment says `name` is the selector stored in existing flows. |
| Local or private endpoints under the target SSRF policy | Not run. The tag's package comment describes an SSRF-safe discovery client. |

## Spike

Package: `packages/lfx-m0-spike`. Wheel: `packages/lfx-m0-spike/dist/lfx_m0_spike-0.1.0-py3-none-any.whl`. SHA-256 `9ab46797127c9465843ce52d2cc0323546ccebbfee1848de38ac0e48bcdb23fc`.

The wheel's only dependency is `lfx>=1.13.5,<1.14`. It does not depend on `langchain-openai`. Its manifest reuses the core `ChatOpenAI` class and sets `api_key_required` to false. Entry point in the wheel: `langflow.extensions` / `lfx-m0-spike = lfx_m0_spike`.

Pytest command, from the repo root, using the Linux 3.13.18 environment:

```bash
.venv/bin/python -m pytest packages/lfx-m0-spike/tests -q
```

Result on 17 December 2026, 12:00 Europe/London: 6 passed.

## Desktop venv install

Pass. Checked on the Mac on 17 December 2026 (Europe/London). The wheel was the one already committed on branch `cursor/milestone-0-compatibility-4f49`. It was not rebuilt. Interpreter: `3.13.18 (main, Nov 11 2026, 00:12:53) [Clang 23.1.3 ]`.

```bash
/Users/ricardo.martins/.langflow/.langflow-venv/bin/python3 -m pip install /tmp/lfx-m0-spike.8gnRQP/langflow-extensions/packages/lfx-m0-spike/dist/lfx_m0_spike-0.1.0-py3-none-any.whl
```

Exit code 0. Pip reported the existing `lfx` 1.13.5 requirement as already satisfied, then `Successfully installed lfx-m0-spike-0.1.0`. No other distribution was installed or upgraded. After install: `lfx-m0-spike` 0.1.0, `lfx` 1.13.5, `langflow` 1.13.5, `langchain-openai` 1.4.1. Location: `/Users/ricardo.martins/.langflow/.langflow-venv/lib/python3.13/site-packages`.

The same interpreter then exited 0 with `distribution lfx-m0-spike 0.1.0`, module import ok, entry point `lfx-m0-spike = lfx_m0_spike` loaded, `discovery_error_count` 0, `discovered_match_count` 1, `provider_id` `local.m0.spike`, `display_name` `M0 Display Label`, canonical name `M0 Compat Spike`, and `manifest_check` ok.

## Desktop UI confirmation pending

This check is not passed. IBM Langflow Desktop was not quit or restarted, so the provider was not confirmed in the UI. That confirmation is pending on Ricardo.

`~/.langflow/data/requirements.txt` was not read or edited. Milestone 1 has not been started.

## Sources

- Mac inspection notes, 17 December 2026 (Europe/London)
- Mac venv install notes, 17 December 2026 (Europe/London)
- https://github.com/langflow-ai/langflow/commit/9988cd26c369ba4522174c670e7a0edaaa9cf393
- `src/bundles/openai-compatible/pyproject.toml` at tag `v1.13.5`
- `src/bundles/openai-compatible/src/lfx_openai_compatible/extension.json` at tag `v1.13.5`
- `src/lfx/src/lfx/extension/manifest.py` at tag `v1.13.5`
- `docs/docs/Lfx/extensions-manifest.mdx` at tag `v1.13.5`
- `docs/versioned_docs/version-1.13.0/Develop/install-custom-dependencies.mdx` at tag `v1.13.5`
