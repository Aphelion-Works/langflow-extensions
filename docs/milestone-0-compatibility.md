# Milestone 0 compatibility

**Checked:** 17 December 2026, 11:41 Europe/London.
**Spec:** `docs/Langflow_Extensions_Project_Brief.md` (revision 1.0, 17 December 2026), copied unchanged from the project upload. SHA-256 `351ad4a7848d6d87c9935a2c79b8970913bfaacab0ffa9bbbd7e4d45326630fc`.
**Result:** Milestone 0 is not passed. The brief's exit gate allows a documented blocker when the intended Desktop version cannot be verified. That is this result. No provider package was scaffolded. Milestone 1 was not started.

The brief names the target application as Langflow Desktop on macOS and states that the precise Desktop, backend, LFX, and Python versions are not supplied. This machine has no Langflow Desktop install from which those versions could be read.

## Versions observed

| Source | What was read | What it is |
|---|---|---|
| Brief, section 1 and section 14 | Desktop, backend, LFX, and Python versions are not supplied | The spec's own statement. No version was filled in. |
| This VM | Ubuntu 24.04.5 LTS, Linux 6.12.115+, CPython 3.12.3 | The check machine. It is not the user's Mac and not a Langflow runtime. |
| This VM | `langflow` and `lfx` are not importable. No `langflow` binary. No `~/.langflow` directory. No `/Users` directory. | Langflow Desktop is not installed here. |
| This repo at `a68644a` | `README.md` only. No lockfile, no package, no requirements file. | Nothing in the repo pins a Langflow version. |
| PyPI `langflow`, fetched 17 December 2026 11:41 Europe/London | Version `1.14.1`. `Requires-Python: >=3.11,<3.15`. | Current published Python package. Not read from an installed Desktop app. |
| GitHub `langflow-ai/langflow` releases, first page, fetched the same day | Newest tag `v1.14.1` (published 2026-12-15T23:06:13Z). Assets on `v1.14.1`, `v1.14.0`, `v1.13.5`, `v1.13.4`, and `v1.13.3` are `langflow-*-py3-none-any.whl` and `langflow_base-*-py3-none-any.whl` only. | Those release asset lists do not include a `.dmg` or `.msi`, so they do not identify an installed Desktop build. |
| `langflow-ai/desktop-updates` `main` `latest.json`, fetched the same time | `"version": "1.6.0"`, `"pub_date": "2025-10-01T12:00:00Z"`, platforms `darwin-aarch64`, `darwin-x86_64`, `windows-x86_64` | Updater manifest in that repository. Not read from the user's Mac. |
| Default branch file `src/bundles/openai-compatible/pyproject.toml` at commit `a4805da6ee89f28e78d285f962bf1206d1e42fce` (latest commit on `main` that touches that path) | Package `lfx-openai-compatible` `0.2.1`. `requires-python = ">=3.10,<3.16"`. Dependencies include `lfx>=1.14.0.dev0,<2.0.0` and `langchain-openai>=1.1.6`. Entry point group `langflow.extensions`. | Upstream default-branch reference. The brief forbids treating `main` as the user's Desktop. |

No Langflow Desktop version, bundled backend version, installed `lfx` version, or Desktop Python version was observed.

## Checks run

1. Read the brief in full.
2. Confirmed the repo has no lockfile and no extension package (`git` status at `a68644a` before this branch).
3. Confirmed this VM does not have Langflow Desktop, a `langflow` or `lfx` module, or a Desktop data directory.
4. Fetched the unversioned Langflow docs pages named in brief section 12: extensions overview, build-your-first-extension, manifest reference, and Desktop custom dependencies. Fetch date 17 December 2026.
5. Read the upstream OpenAI-compatible `pyproject.toml` on default-branch commit `a4805da6ee89f28e78d285f962bf1206d1e42fce`.
6. Listed the five newest `langflow-ai/langflow` GitHub releases and their asset names.
7. Read PyPI `langflow` metadata and `langflow-ai/desktop-updates` `latest.json`.

Not run, because there is no target version and no installed app:

- `lfx extension validate`
- `lfx extension list`
- entry-point load in a target-version environment
- install through `~/.langflow/data/requirements.txt`
- Desktop restart, provider picker, saved-flow rename, or export/import
- any live or mock model call

`lfx` was not installed from PyPI for this check. A current PyPI install would exercise a published package, and the brief says that package must not be assumed to match the Mac.

## Milestone 0 acceptance

The brief's Milestone 0 (section 11) is the compatibility proof. Section 9 AC-01 through AC-10 are the later manual Desktop acceptance checklist. They were not run and are not scored here.

| Criterion (brief section 11) | Result | Evidence |
|---|---|---|
| Obtain the actual Desktop, backend, and LFX version when it is not in the spec | Blocked | The brief says the versions are not supplied. This VM cannot read them from an installed app. |
| Inspect the matching upstream tag or commit | Blocked | There is no Desktop version to match. Default-branch files were read only as public reference and are not a pin. |
| Scaffold one provider-only extension | Blocked | Not started. Scaffolding against `main` or PyPI `1.14.1` would assume a version the spec says not to assume. |
| Manifest validation and entry-point load in a target-version environment | Blocked | `lfx` is not installed. No target environment exists on this VM. |
| Verify Desktop installation on the user's Mac | Blocked | This machine is Linux. Langflow Desktop is not installed. The Mac path `~/.langflow/data/requirements.txt` is not present here. |
| Confirm stable canonical identity and separate `display_name` on the target version | Blocked | Current public manifest docs describe that split. It was not executed against an installed Desktop build. |
| Record evidence and blockers | Pass | This file. |

Section 4.2 questions, same evidence:

| Question | Result |
|---|---|
| Exact Desktop, backend, `lfx`, `langchain-openai`, and Python versions present on the target | Blocked. Not observed. |
| Provider-only manifests, independent names, and `display_name` in every selector | Blocked on the installed app. Public docs describe provider-only manifests and a separate `display_name`. Selector rendering was not tested. |
| Valid manifest fields, credential keys, and lazy-discovery signatures for that release | Blocked. The public manifest reference lists the fields below. They were not validated with the target `lfx`. |
| Desktop package manager installs and replaces a local or private wheel | Blocked. Docs show `DEPENDENCY==VERSION` lines in the Desktop `requirements.txt`. They do not show a local wheel path. That behavior was not tested. |
| How provider credentials bind for authenticated and unauthenticated endpoints | Blocked. Not tested. |
| Exported agent keeps canonical identity after a display-name rename and import | Blocked. Not tested. |
| Supported way to allow local or private endpoints under the target SSRF policy | Blocked. Not tested. The default-branch OpenAI-compatible package comment says its discovery uses an SSRF-safe client. That comment was not executed. |

## Public contract read from upstream docs

These statements come from the docs pages fetched on 17 December 2026. They describe the published documentation. They are not a certification of the user's Desktop build.

**Load path**

- An extension is a pip-installable package. The quickstart says discovery happens when the Langflow server starts after `pip install`.
- The default-branch OpenAI-compatible package declares `[project.entry-points."langflow.extensions"]`, mapping the package name to its import package. The brief names that same entry-point group.
- A provider-only manifest omits `bundles` and lists `providers`. The manifest reference says an extension must declare at least one bundle or one provider.
- Documented validator: `lfx extension validate <path>`. Documented dev load: `lfx extension dev`. Documented schema export: `lfx extension schema`.
- Desktop dependencies, macOS: `/Users/USER/.langflow/data/requirements.txt`. Windows docs path on the same page: `C:\Users\USER\AppData\Roaming\com.Langflow\data\requirements.txt`. Entries are `DEPENDENCY==VERSION`. Restart installs them.
- This project is a provider-manifest extension. The custom-component directory variable `LANGFLOW_COMPONENTS_PATH` is a different loading mechanism and was not used as the Milestone 0 load path.

**Provider manifest fields named by the current manifest reference**

- Required provider `name` (canonical name used by saved flows and selectors).
- Optional `provider_id` (stable machine id, pattern `^[a-z0-9][a-z0-9._-]*$`). Docs say a legacy manifest that omits it receives an id derived from `name`.
- Optional `display_name`. The same page says it can change without changing `provider_id` or saved-flow identity.
- Optional `aliases`.
- Required `metadata`, including `mapping.model_class`.
- Optional lazy `model_class` (`module`, `attr`, optional `install_hint`), `live_discovery`, `validator`, and `catalog_loader` as `module:callable` strings.
- Optional `api_key_required` (default true), `live`, and `conditional_live`.
- Built-in provider names take precedence (`provider-skipped`). Stable-id or alias collisions are `provider-invalid`.
- Schema URL written on that page: `https://schemas.langflow.org/extension/v1.json`. Compatibility field: `lfx.compat`, with v0 documented as accepting `"1"`.

The quickstart's Python prerequisite range is 3.11 through 3.14. That range was read from the docs page. It was not read from the Desktop app.

## Blocker that needs Ricardo

Milestone 0 cannot continue until the installed Langflow Desktop version is known.

From the Mac app, the needed facts are the Desktop version shown in the application, plus the bundled backend, `lfx`, and Python versions if the app or its data directory exposes them. With that version, the matching upstream tag can be inspected, a single provider-only package can be validated with that `lfx`, and Desktop install can be checked on the Mac.

Until then, no Desktop compatibility result is claimed, and no extension package should be built against default-branch `main` or against PyPI `langflow` 1.14.1 as if it were the installed app.

## Sources

- https://docs.langflow.org/extensions-overview
- https://docs.langflow.org/extensions-quickstart
- https://docs.langflow.org/extensions-manifest
- https://docs.langflow.org/install-custom-dependencies
- https://github.com/langflow-ai/langflow/blob/a4805da6ee89f28e78d285f962bf1206d1e42fce/src/bundles/openai-compatible/pyproject.toml
- https://github.com/langflow-ai/langflow/releases/tag/v1.14.1
- https://pypi.org/pypi/langflow/json
- https://raw.githubusercontent.com/langflow-ai/desktop-updates/main/latest.json
