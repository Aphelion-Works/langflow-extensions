# Langflow provider extensions — project requirements and technical plan

**Document purpose:** Self-contained implementation brief for Codex in a new GitHub-connected coding environment.  
**Target:** Langflow Desktop on macOS.  
**Status:** Requirements and proposed architecture; implementation and compatibility certification are still to be completed.  
**Revision:** 1.0 — 17 December 2026.

---

## 1. Executive summary

Build an open, maintainable project containing **two independently installable Langflow extensions**:

1. **`lfx-llamacpp`** — a dedicated llama.cpp model provider, selectable by name in Langflow's normal Model Providers settings and model picker, for models already served by a local or remote llama.cpp server.
2. **`lfx-custom-providers`** — a generic provider extension plus management utility that lets the user register, rename, configure, and remove any number of distinct OpenAI-compatible model endpoints, without a fixed number of provider slots. Each endpoint must behave as a separate provider in Langflow's native interface.

Langflow already supports installing extension packages and registering model providers via provider manifests. Its stock OpenAI Compatible provider currently holds one endpoint at a time. This project extends that capability without replacing any built-in provider, maintaining a fork of Langflow, or introducing an additional model gateway.

The extensions support the user's broader goal of building a visually managed, locally running workforce of AI agents. Agents will be composed in Langflow, may use either local or remote models, and eventually have their definitions backed up to a private GitHub repository. Agent backup is a separate follow-on feature, not a prerequisite for these two extensions.

### User context and decisions already agreed

- The user runs Langflow Desktop on a Mac and already has model inference infrastructure configured.
- The user works at Gravitee. Do not introduce or recommend another model gateway or proxy as a requirement; requests go directly to the configured endpoints (including an existing Gravitee endpoint if the user chooses).
- A distinct llama.cpp extension and a distinct generic OpenAI-compatible provider extension are required, not one combined extension.
- The generic extension must accommodate more than two providers and must allow display-name changes without breaking saved agents.
- The user's preferred interface is visual. A small local provider manager is the proposed UX, with a CLI/configuration interface for automation and recovery.
- Keep code, documentation, tests and reproducible provider identities in Git. Do not put secrets, private conversation histories or live databases in Git.
- The precise Langflow Desktop application version, backend/LFX version and Python runtime are **not yet supplied**. Do not assume them; compatibility verification is the first gate.

## 2. Objectives and non-goals

### Objectives

- Register additional providers as first-class, individually selectable entries using Langflow's supported extension system.
- Support multiple simultaneous OpenAI-compatible endpoints, including endpoints that expose identical model IDs.
- Let an agent select one provider while another agent selects a different provider in the same flow or project.
- Keep built-in OpenAI, OpenAI Compatible, and all other installed providers intact.
- Make provider registration reusable, human-readable, and recoverable after a machine replacement.
- Provide safe setup, upgrade, uninstall and troubleshooting workflows for the actual macOS Desktop runtime.
- Automate manifest generation, validation, tests and packaging where possible.
- Preserve provider identity across display-name changes, package rebuilds, and restoration of exported flows.

### Non-goals for the first release

- Implementing a new LLM runtime, downloading GGUF models or starting/stopping llama.cpp automatically.
- Creating an inference gateway, request-routing proxy, or new cloud service.
- Forking Langflow, monkey-patching its core registry, injecting JavaScript into its built-in UI, or editing its private database tables.
- Requiring a patched Langflow Desktop application.
- Seamless live registration/removal in an already-running Langflow process. A restart is acceptable and is the conservative baseline.
- Automatically claiming that all discovered models support embeddings, multimodal inputs, tools, structured output or any specific inference parameter.
- Automatically pushing private configuration or credentials to GitHub.
- Building agent workflows or GitHub backup synchronization in the first extension release.

## 3. Product requirements

### 3.1 Dedicated llama.cpp extension

**Package name:** `lfx-llamacpp` (provisional distribution name; confirm it does not collide with installed/public packages).  
**Provider display name:** `llama.cpp` (or a clear unique equivalent if that label collides in the target registry).  
**Stable provider ID:** `local.llamacpp` (proposed; keep immutable after release).  
**Scope:** Connect to an existing llama.cpp HTTP server; no model hosting inside the extension.

| ID | Requirement | Priority |
|---|---|---|
| LL-01 | Appear as a separate provider in native Langflow settings and as a selectable model source for Agent and Language Model components. | Must |
| LL-02 | Accept a configurable OpenAI-compatible API base URL on the local machine, LAN, or remote server. | Must |
| LL-03 | Support independently configurable optional API authentication, including explicitly unauthenticated local servers. | Must |
| LL-04 | Discover exact model IDs using the server's OpenAI-compatible model-list endpoint, normally `/v1/models`. | Must |
| LL-05 | Generate chat completions and support streaming where the target server/model supports it. | Must |
| LL-06 | Support agent function/tool calling when the chosen model and its chat template support it; clearly document limitations. | Must |
| LL-07 | Work with a manually configured model ID when discovery is unavailable, if supported by the target version's registry; otherwise report the limitation clearly and offer a verified alternative. | Should |
| LL-08 | Expose only supported generation settings (for example temperature, max output tokens and request timeout); avoid unconditionally sending vendor-specific parameters. | Should |
| LL-09 | Optional embeddings and additional server capabilities only when explicitly configured and verified; do not advertise them for every model. | Could |
| LL-10 | Handle unreachable servers, invalid model IDs, authorization errors and model-loading delays with clear, redacted diagnostics. | Must |

**Example setup (not a mandatory port):**

```text
Provider: llama.cpp
API base URL: http://127.0.0.1:8080/v1
Authentication: none (or a llama.cpp server API key)
Model: exact ID returned by GET /v1/models
```

A user may use a different port, custom URL prefix or remote TLS endpoint. The extension must not require port 8080 specifically.

### 3.2 Generic OpenAI-compatible provider extension

**Package name:** `lfx-custom-providers` (provisional; verify naming).  
**Purpose:** Register a variable-sized set of model-provider definitions through the public extension manifest mechanism.

| ID | Requirement | Priority |
|---|---|---|
| CP-01 | Register an arbitrary number of distinct providers without consuming or replacing built-in provider slots. No hardcoded UI or manifest slots. | Must |
| CP-02 | Give each provider an independently configurable display name, API base URL and optional API key. | Must |
| CP-03 | Maintain an immutable provider ID, canonical name and credential-key namespace independent of its mutable display label. | Must |
| CP-04 | Provide create, list, rename and remove operations, through a visual manager and a scriptable CLI/config representation. | Must |
| CP-05 | Each provider has independent model discovery and request routing; same model names at different endpoints are allowed and never merged. | Must |
| CP-06 | Discover models using the selected endpoint's OpenAI-compatible model-list route. Preserve precise model IDs, including slashes and other provider-supported identifiers. | Must |
| CP-07 | Allow two or more agents in one Langflow flow to use different registered providers; also allow use of llama.cpp and stock providers concurrently. | Must |
| CP-08 | A label-only rename preserves saved-flow references and stored credential-variable names. Test this against a real exported/imported flow. | Must |
| CP-09 | Provider definitions can be exported/imported without credentials, preserving stable IDs; restoration on a new machine regenerates the same registry entries. | Must |
| CP-10 | Support provider-specific authentication/endpoint errors without affecting unrelated registered providers. | Must |
| CP-11 | Allow manual model entry or an explicit static catalog for endpoints without model listing, only if supported and tested in target registry. | Should |
| CP-12 | Allow explicit capability overrides such as tool support, embeddings and optional custom headers (the latter only if supported by the public API and safely managed). | Should / future |
| CP-13 | Support multiple custom providers plus llama.cpp with no cross-provider credential leakage. | Must |

There is no requirement for infinite computational resources. “Any number” means data-driven registration without an artificial fixed slot count. Test at least one, two and twenty generated definitions. Network discovery must remain bounded and should not synchronously block the entire interface because one endpoint is unreachable.

### 3.3 Provider manager UX

The default design is a **small standalone local visual manager**. It is part of the generic extension project, not an additional Langflow provider extension or a model gateway.

Suggested screens:

1. **Providers list:** display name, immutable ID (in details), configuration status, add/rename/remove actions, pending-restart state.
2. **Add provider:** display name; optional initial API-root URL if it is safe to persist in configuration; confirmation of a stable generated ID. The API key itself remains in Langflow's credential management.
3. **Edit provider:** rename the display label without modifying its canonical identity. Changing the endpoint is separately handled as a connection update, not as a rename.
4. **Remove provider:** warn that saved flows referencing this provider may stop working. Require deliberate confirmation. Do not delete credentials or rewrite flows automatically.
5. **Apply and install:** validate definitions, regenerate the extension manifest/package, show exactly what will change, and request a restart. Do not terminate a running agent task or install over a running Desktop process silently.
6. **Export/import definitions:** schema-versioned configuration with stable IDs and optional non-secret endpoint metadata. Exclude credentials always. Reject duplicate IDs, malformed names and name collisions; do not silently replace existing providers.
7. **Diagnostics:** report target version, manifest validation status, detected extension version, installation state, and actionable errors without leaking sensitive endpoint credentials.

Visual manager technology is intentionally flexible: a small macOS-compatible Python GUI or local-only web UI is acceptable. A CLI and editable JSON are required for repeatable setup and recovery. For a browser UI, bind only to loopback by default, protect all modifying operations against unexpected local/browser requests, and avoid opening a publicly reachable server. Never allow arbitrary shell commands, arbitrary Python code, or arbitrary filesystem paths from the provider-name input. Provide scripts/functions a testable interface independent of the GUI.

Example CLI UX (proposed, not yet implemented):

```bash
langflow-providers add --name "Gravitee Gateway"
langflow-providers add --name "Remote Inference"
langflow-providers list
langflow-providers rename <provider-id> --name "Gravitee Production"
langflow-providers export ./providers.json
langflow-providers import ./providers.json
langflow-providers build
langflow-providers install --desktop
```

Keep commands non-destructive by default; provide --help, useful exit codes, dry runs for installation/removal where practical, and a stated rollback method.

## 4. Architecture and public API integration

### 4.1 High-level architecture

```mermaid
flowchart TD
    Manager["Generic visual manager / CLI"] --> Config["Provider registry JSON (no credentials)"]
    Config --> Generator["Manifest + discovery wrapper generator"]
    Generator --> GenericWheel["lfx-custom-providers wheel"]
    LlamaWheel["lfx-llamacpp wheel"] --> Registry["Langflow provider registry on startup"]
    GenericWheel --> Registry
    Registry --> Settings["Native Model Providers settings"]
    Settings --> AgentA["Agent A"]
    Settings --> AgentB["Agent B"]
    Settings --> AgentC["Agent C"]
    AgentA --> API1["Custom endpoint A"]
    AgentB --> API2["Custom endpoint B"]
    AgentC --> Llama["llama.cpp server"]
```

The graphical manager does not relay inference requests. Both extension packages load into Langflow's own Python environment. Agents talk directly to the selected configured model provider.

### 4.2 Extension mechanism and version compatibility

Langflow documents a provider-only extension format with an `extension.json` manifest. The registry integrates its `providers[]` entries at load time. The supported manifest API includes, in the relevant versions:

- Provider canonical `name`, stable `provider_id`, user-facing `display_name`, and optional aliases.
- Provider metadata, including credential variables and model-class mappings.
- Optional lazy class import references.
- Optional live discovery, credential validator, and catalog hooks.
- Independent package discovery using the `langflow.extensions` entry-point.

Use the **specific target release** of Langflow/LFX, not the moving main branch, as the source of truth. The latest upstream OpenAI-compatible provider is an excellent reference, but version-specific private helpers may change.

The first technical spike must answer these questions:

1. Which exact Langflow Desktop, bundled backend, `lfx`, `langchain-openai`, and Python versions are present?
2. Does that version support provider-only manifests, independently named entries, and `display_name` rendering in every relevant selector?
3. Which manifest fields/credential mapping keys and lazy-discovery hook signatures are valid in that release?
4. Can the Desktop package manager reliably install a locally built or privately hosted wheel, and replace it on subsequent manager updates?
5. How are provider-specific credentials loaded, validated and bound to the chat model for both authenticated and explicitly unauthenticated endpoints?
6. Does an exported agent preserve canonical provider identity after a display-name rename and import?
7. What supported mechanism permits local/private endpoints under the target's SSRF policy?

Document findings in `docs/compatibility.md`. If a required stable API is not present, stop and propose a version upgrade or a clearly described supported alternative before implementing incompatible patches. Do not silently fall back to repurposing the built-in OpenAI slot.

### 4.3 Manifest-generation strategy for generic providers

The provider registry is loaded from installed manifests. The documented extension mechanism does not establish a supported method for injecting an arbitrary new Add Provider UI button into Langflow Desktop settings or for live registration at will. Therefore:

- Persist provider definitions in a versioned, local JSON configuration managed by the standalone utility.
- Generate the generic extension's provider manifest from that configuration.
- Generate deterministic, importable discovery/validator wrapper functions (or a verified declarative hook mechanism for the target version) for each provider.
- Build a versioned wheel, validate it, then install it into Langflow Desktop's verified Python environment.
- Reopen Langflow to register the updated provider list.
- Maintain the previous configuration and wheel as a rollback point.

Do not dynamically evaluate arbitrary user input, modify Langflow core files or mutate manifests inside an installed package behind the package manager's back. Coordinate manifest generation and package installation through staging and explicit versioning; rebuilding a changed wheel under an indistinguishable cached version must not result in a stale install. The initial empty-provider state must also be handled: if the extension schema requires at least one provider or bundle, do not install an invalid empty manifest; clearly show that no generated provider package is needed until one is created.

### 4.4 Proposed non-secret provider registry schema

Example (adapt to the final validated schema; no secret values):

```json
{
  "schema_version": 1,
  "providers": [
    {
      "id": "local.compat.7e5308b5",
      "canonical_name": "Custom OpenAI 7e5308b5",
      "display_name": "Gravitee Gateway",
      "kind": "openai_compatible",
      "base_url_variable": "LF_CUSTOM_7E5308B5_BASE_URL",
      "api_key_variable": "LF_CUSTOM_7E5308B5_API_KEY",
      "capabilities": {
        "chat": true,
        "tool_calling": "auto_or_explicit",
        "embeddings": false
      }
    }
  ]
}
```

Design notes:

- Generate random persisted identifiers (for example UUIDs) with a safe short representation for variable names; validate uniqueness and collisions before build.
- The ID, canonical name and variable keys never change after provider creation. The mutable label is mapped to `display_name` if the target API supports it. Never derive identity repeatedly from the current display label.
- Do not rename model IDs or merge providers merely because they expose the same model ID. Provider + model together determine an agent's selected target.
- Defaults and optional endpoint metadata must be explicit. URLs may disclose private infrastructure; omit them from Git by default or require an intentional non-secret configuration export.
- Keep the schema suitable for deterministic export, diffing, migration and restoration. Store local config atomically (temporary file + validated rename) with backups.
- If the target UI ignores display_name, do not promise transparent rename. Either upgrade to a supporting version or design a tested migration/alias strategy with explicit user approval.

### 4.5 Integration with native provider model and settings

Generate one provider descriptor for each persisted definition. Use a supported OpenAI-compatible LangChain chat class (the upstream example uses `ChatOpenAI` from `langchain_openai`) or a narrow adapter only when necessary for verified auth/capability behavior.

Each descriptor should contain:

- Immutable canonical name and provider ID; separately mutable display name.
- Distinct Base URL and API Key variable keys, with correct secret metadata and model-parameter mapping for the target version.
- A model class reference compatible with the target registry. Reuse built-in class registration only when explicitly supported; no collisions.
- Provider-specific live-discovery callable binding the correct user and variable namespace.
- A validator that uses only the selected provider's credentials and returns an actionable error without logging the key.
- Capabilities supported by actual endpoint/model or explicit operator configuration. Do not advertise embeddings or tools automatically simply because the endpoint exposes a models list.

Author this against the [manifest reference](https://docs.langflow.org/extensions-manifest) and the upstream [OpenAI Compatible extension](https://github.com/langflow-ai/langflow/tree/main/src/bundles/openai-compatible). Consult upstream code and pin a verified release/commit in compatibility notes. Respect upstream license and attribution requirements if borrowing code.

## 5. Networking and model behavior

### 5.1 Endpoint discovery

- The configured API root is the source of truth for both discovery and inference. Usually this ends in `/v1`; a provider can expose a longer route prefix. Document exact URL semantics and avoid appending duplicate `/v1` or stripping gateway route prefixes.
- Construct the discovery URL from the validated root plus `/models`; if the UX accepts a bare origin, explicitly normalize it to the required API root. Ensure the generated model class receives the same root.
- Accept the normal OpenAI-style `{"data":[{"id":"model-id"}]}` response and validate types; handle duplicate rows, empty lists and malformed bodies without crashing. Preserve model IDs exactly.
- Set bounded timeouts, no unsafe redirects, and an appropriate retry/cache strategy per provider and user. A slow or down provider must degrade independently. Never retry authentication failures blindly.
- Use the version-appropriate Langflow SSRF-safe HTTP discovery utility and preserve its protections for both discovery and inference. Allow only specifically approved hosts for local/LAN/private endpoints. Do not disable SSRF globally to make localhost work.
- Keep model discovery separate from any costly inference validation. Do not perform background completions merely to populate a model list.

### 5.2 Inference and capability handling

- Send chat requests through the correct selected endpoint and only that provider's credential.
- Use standard chat completion semantics first; support streaming with correct end-of-stream handling.
- Validate tool calls using a deterministic test tool and an actual llama.cpp model known to have a tool-aware chat template. Tool-call format and reliability depend on model/server setup.
- Test optional parameters across supported endpoints. Unsupported parameters should not produce an unusable default; omit or configure them explicitly.
- Do not use llama.cpp internal `/tools` endpoints or enable server-side filesystem/command tools as part of this extension. Langflow tools should remain configured and controlled in Langflow.
- Support authenticated and intentional no-auth configurations separately. Verify that LangChain or environment fallback does **not** send the user's real `OPENAI_API_KEY` or another provider's token to a no-auth endpoint. If an SDK requires a dummy token, use a clearly non-secret placeholder only for an explicitly unauthenticated endpoint and verify behavior against that server.
- Exclude embeddings from the acceptance baseline unless they are explicitly enabled and tested with appropriate embedding models.

## 6. Security, privacy and reliability requirements

- Use Langflow's encrypted credential/global-variable mechanisms where supported. No plaintext keys in source, registry JSON, generated manifest, generated wheel, installer args, logs, screenshots, test fixtures or GitHub Actions output.
- Validate scheme (HTTP or HTTPS permitted according to local/private policy), host and path. Reject embedded URL credentials, unsupported schemes, fragments and unintended query-string credentials. Use secure TLS verification by default; no universal TLS-verification disable flag.
- Distinct provider credential keys are mandatory; reject conflicting variable keys.
- Avoid redirecting authorization headers to different hosts. Apply native SSRF and credential-isolation protections; don't bypass them via a custom discovery client.
- Do not expose local provider manager outside loopback. Protect mutations and restrict file paths to expected project/config/install directories. Avoid shell interpolation of user-supplied identifiers or URLs.
- Protect saved local config permissions and avoid storing API keys even when the user requests “export all provider definitions.” Mark internal endpoint addresses as potentially sensitive and opt-in for remote backups.
- Stage and validate updates before replacing configuration or installing wheels. On failure, leave the last known good state recoverable.
- Preserve Langflow's existing settings and providers. Uninstall only the relevant extension; do not remove unrelated user data. Warn when removing a provider referenced by existing flows.
- Use minimal dependencies, version bounds supported by target release, dependency scans and secret scanning. Never perform an unattended Langflow core upgrade.
- Keep logs concise, redacted and locally accessible. No telemetry or cloud service is required.

## 7. Repository and packaging plan

Suggested monorepo layout:

```text
langflow-extensions/
├── README.md
├── LICENSE
├── .gitignore
├── docs/
│   ├── requirements.md
│   ├── architecture.md
│   ├── compatibility.md
│   ├── macos-desktop-install.md
│   ├── provider-manager.md
│   ├── troubleshooting.md
│   └── security.md
├── packages/
│   ├── lfx-llamacpp/
│   │   ├── pyproject.toml
│   │   ├── README.md
│   │   ├── src/lfx_llamacpp/
│   │   │   ├── __init__.py
│   │   │   ├── extension.json
│   │   │   └── discovery.py
│   │   └── tests/
│   └── lfx-custom-providers/
│       ├── pyproject.toml
│       ├── README.md
│       ├── src/lfx_custom_providers/
│       │   ├── __init__.py
│       │   ├── registry_schema.py
│       │   ├── discover.py
│       │   ├── generation.py
│       │   ├── manager_cli.py
│       │   └── manager_ui.py
│       ├── templates/
│       └── tests/
├── examples/
│   ├── providers.example.json
│   └── flows/
│       └── two-providers-smoke-flow.json (after validated export)
├── tests/
│   ├── mock_openai_servers/
│   ├── integration/
│   └── desktop_smoke_checklist.md
└── .github/workflows/
    ├── ci.yml
    └── release.yml
```

The generic package's final installed manifest and wrapper module(s) may be generated per local registry. The source repository should identify what is generated, what is authored, and what must not be committed. A manager/template package with an empty registry must not be presented as a valid provider-only Langflow extension if an empty manifest is disallowed.

Packaging:

- Two separately versioned distributions, no dependency from one extension to the other.
- Follow the target version's supported manifest discovery pattern using the `langflow.extensions` entry-point. Include runtime manifest and discovery hooks in the installed wheel.
- Prefer a standard Python build backend and dependency metadata consistent with the upstream extension and supported target release. Avoid duplicating or upgrading Langflow/LFX dependencies unnecessarily.
- Produce wheels and source archives where appropriate; the generic manager should generate a provider-specific wheel locally without including secrets.
- Install and test each alone and then together, plus stock providers.
- Version releases and provide rollback instructions and checksums. Do not claim support for any Langflow version / Python combination not exercised.

## 8. macOS Langflow Desktop installation and upgrades

This is a critical acceptance gate, not just a documentation task. Installing a package into a random Homebrew/system Python interpreter will not make it available to the Desktop app.

The documented Desktop dependency mechanism on macOS uses:

```text
~/.langflow/data/requirements.txt
```

The documentation describes package entries and restart-based installation. Whether the Desktop launcher accepts a local wheel reference or private artifact URL, and how it refreshes changed wheels, must be verified for the actual installed version before we recommend exact commands.

Plan:

1. Locate and record the running application's backend Python/LFX environment and its version safely, using the documented mechanisms when available.
2. Verify supported installation into that exact environment through Desktop's dependency mechanism; test local wheel references and/or a documented package install alternative. Do not assume a remote/private repository is an accessible package index.
3. Backup existing requirements/config entries without replacing unrelated entries. Never ship or overwrite the user's live database.
4. Install `lfx-llamacpp` independently, restart, verify the new provider appears; install the generic extension separately and perform the same check.
5. Define a reproducible install/update command or visual-manager Apply workflow using the verified route; make it explicit which application needs to be closed/restarted.
6. Confirm a freshly generated generic wheel registers new labels and provider IDs after restart. Confirm rename keeps existing flows usable; confirm old packages restore the last-known-good registry on rollback.
7. Document uninstall of either extension, restoration from Git, and the behavior on future Desktop dependency refreshes/updates.
8. If Desktop cannot safely load the extension on the user's version, report the blocker and request approval for a supported upgrade or alternate Langflow deployment. Do not patch the application bundle or claim Desktop support based solely on a server-mode test.

## 9. Testing and acceptance criteria

### Unit tests

- Registry schema validation: empty state, one, two, twenty providers, unique canonical names/IDs/variable keys, invalid names, reserved/built-in collisions, duplicate entries.
- Add/rename/remove/export/import operations; unchanged stable identity and credential names; deterministic generation for the same config; schema migration and backup recovery.
- URL normalization for bare host, explicit `/v1`, prefixed route, trailing slash, invalid scheme and embedded credentials; safe handling of redirects.
- Model-list parsing: valid IDs, same ID at different providers, duplicates, malformed data, empty response and HTTP errors. Ensure errors are redacted.
- Verify generated manifest schema and provider-specific hook bindings without arbitrary code execution.
- No plaintext secrets in exported files, package content, or logs.

### Integration tests using controlled local mock APIs

Launch two mock OpenAI-compatible servers under separate base URLs. Each exposes the same model ID (e.g. `shared-model`) but answers with a different deterministic token. Require distinct bearer tokens if authentication is enabled. No real remote model calls are required for routine CI.

Test:

1. Install both custom provider entries and the dedicated llama.cpp extension in a clean target-version environment using supported package installation.
2. Validate extension manifests with the target LFX tooling (`lfx extension validate`, exact path/options to be verified) and confirm the registry contains both custom providers, llama.cpp and the stock providers.
3. Discover models separately from each endpoint; select the same model ID on each, and ensure every request reaches the correct server with its own expected authentication.
4. Test non-streamed and streamed chat, and a deterministic mock tool-call/response cycle.
5. Test unauthenticated endpoint behavior with an unrelated OpenAI key present in the process environment; verify it is not sent.
6. Simulate 401/403, bad response, timeout, unreachable server and model-not-found for one provider; verify the others still work.
7. Rename one provider, regenerate package, restart and re-run a saved/exported flow against the expected endpoint without editing the flow.
8. Export and restore registry definitions + flows to a clean environment. Re-enter credentials separately; verify stable IDs and same selection.
9. Add a third provider and remove a deliberately unused provider; verify built-in providers remain and the other entries still work.
10. Test both extension install orders and uninstallation of one without the other.

### Live llama.cpp smoke tests

- Run against a real user-configured llama.cpp server with a known model ID; verify discovery and text generation.
- Verify streaming.
- With a tool-capable model/template, run a Langflow Agent that calls a harmless deterministic tool. Document server/model/template prerequisites. Treat failure on a non-tool-capable model as a documented compatibility limitation, not evidence of generic tool support.
- Test authenticated and no-auth setups if both are available. Embeddings only if a suitable model/server is configured and the feature is declared supported.
- No expensive model downloads or real external credentials in the default CI pipeline.

### Mandatory manual macOS Desktop acceptance

The final release must include a completed checklist from the user's Mac:

| ID | Scenario | Pass criteria |
|---|---|---|
| AC-01 | Install llama.cpp extension only | New native provider appears and a real model can generate a reply. |
| AC-02 | Install generic extension with two entries | Both entries have independent native settings and selectable models. |
| AC-03 | Configure two agents concurrently | Each agent calls its own endpoint using the correct model + credentials. |
| AC-04 | Rename an entry in manager | After rebuild/restart, new display name appears; a previously saved agent works without editing its provider reference. |
| AC-05 | Add more than two entries | Third and subsequent entries register without core edits or fixed-slot hacks. |
| AC-06 | Offline/error behavior | One down endpoint does not disable unrelated entries; useful diagnostics and no credential leakage. |
| AC-07 | Restart and upgrade | Stable identities and provider definitions survive normal app restart and manager rebuild. |
| AC-08 | Restore on another clean installation | Imported definitions and flows resolve to expected provider IDs after credentials are re-entered. |
| AC-09 | Rollback/uninstall | Revert/remove either extension independently, preserve stock configuration and saved files. |
| AC-10 | Tool calling | A selected known tool-capable model executes a harmless Langflow tool and returns a valid response. |

Record exact test versions, environment, test date, passed/failed/skipped status and evidence. Tests in OSS server mode are useful but do not substitute for AC-01 through AC-10 on Desktop.

## 10. CI, releases and maintainability

- Use GitHub Actions with a Linux test matrix and macOS where practical, covering supported Python/LFX combinations after the compatibility spike. Avoid blindly testing the latest dependency set under a claim of supporting older Desktop builds.
- Run lint/format, type checks where useful, unit tests, manifest validation, mock integration tests and wheel build/inspection.
- Use explicit dependency versions or bounded constraints with a lockfile for development, and reproducible release build steps. Prefer a small testable dependency footprint.
- Do not require provider API keys, cloud accounts or real models for ordinary pull-request CI. Never publish private configuration as an artifact.
- Verify wheel content, including the manifest, entry point and expected helper modules; perform an install smoke test in a clean venv.
- For release tags, generate versioned artifacts, checksums and release notes. Do not publish to PyPI or a public GitHub repository without explicit authorization.
- Keep upstream API references and release-specific compatibility records in docs; use regression tests to catch changes in provider registration or model parameters.
- Include a safe fictional provider example and a validated example flow without credentials. Store no production endpoint information in fixtures.

## 11. Delivery milestones and Codex work plan

### Milestone 0 — Compatibility proof (first task)

Request the actual Desktop/Backend/LFX version from the user if it is not available. Inspect the matching upstream tag/commit. Scaffold a minimal provider-only extension with one unique provider, confirm manifest validation and entry-point loading in a target-version test environment, then verify Desktop installation on the user's Mac. Check that stable canonical identity and display-name separation are supported. Record evidence and blockers in compatibility notes.

**Exit gate:** verified extension registration/installation path for the intended Desktop version, or a clearly documented blocker and user decision. Don't start with an unsupported fork.

### Milestone 1 — llama.cpp package

Implement the dedicated provider with safe discovery, credential validation, chat model integration, configuration and docs. Add mock tests and a live-server smoke checklist. Package independently.

**Exit gate:** LL must requirements satisfied, package validation/install passes, Desktop acceptance demonstrated or explicitly marked pending.

### Milestone 2 — generic provider registration engine

Implement the versioned provider configuration, identity/credential namespace generation, manifest/wrapper generator, deterministic package build, and CLI operations. Test variable provider counts and separate discovery, auth and inference. Ensure the stock provider is untouched.

**Exit gate:** CP must requirements except visual UX are satisfied; rename/reimport regression tests pass on actual target API.

### Milestone 3 — visual manager

Implement the local GUI on top of the tested service/CLI operations, with validation, add/rename/remove, export/import, preview, explicit Apply/Install and restart guidance. Add safe rollback and diagnostics. Do not duplicate runtime logic in GUI.

**Exit gate:** provider operations usable without routine terminal commands; no secret persistence; generated provider identities preserved; no unconfirmed in-place process termination.

### Milestone 4 — Desktop hardening and release

Run combined real Desktop smoke tests; document target version, supported install path, server setup, error troubleshooting, upgrade/rollback and disaster recovery. Build separate wheels, README, example config and tests. Establish CI and versioned releases, with private repo by default.

**Exit gate:** acceptance checklist, verified artifacts, clean Git status, no credentials, limitations documented. User can install packages individually.

### Milestone 5 — agent backups (separate follow-on feature)

After the provider extensions are stable, implement a one-way automatic export from Langflow to a private Git repository, with explicit restore in the reverse direction:

- Export agent definitions and workflows via the supported Langflow export API as inspectable JSON. Preserve references and provider identity.
- Use a local scheduled export tool (e.g. macOS launchd), not a requirement to expose localhost publicly.
- Exclude API keys, credentials, memory, chat history and private files; inspect exports even when credential export is disabled.
- Canonicalize JSON for useful Git diffs without changing required semantics/IDs.
- Commit only actual changed, validated exports; handle Git conflicts, failures and re-try without force-pushing or silently deleting user files.
- Store extension/provider definitions separately from secrets, restore onto a fresh machine, and reconnect credentials.
- Back up operational memory/databases and documents separately. Git is not the complete live-state backup.

Treat this feature as a new workstream/specification. Do not bundle it as an inference dependency or block the extension release on it.

## 12. Source references for Codex

Start with authoritative project documentation and the corresponding **version-tagged** upstream source; moving branches are useful references but not a compatibility guarantee.

- [Langflow Extensions overview](https://docs.langflow.org/extensions-overview)
- [Langflow Build your first extension](https://docs.langflow.org/extensions-quickstart)
- [Langflow extension manifest reference](https://docs.langflow.org/extensions-manifest)
- [Langflow bundle API contract](https://github.com/langflow-ai/langflow/blob/main/BUNDLE_API.md)
- [Upstream OpenAI Compatible provider extension](https://github.com/langflow-ai/langflow/tree/main/src/bundles/openai-compatible)
- [Upstream provider manifest example](https://github.com/langflow-ai/langflow/blob/main/src/bundles/openai-compatible/src/lfx_openai_compatible/extension.json)
- [Upstream discovery/validation example](https://github.com/langflow-ai/langflow/blob/main/src/bundles/openai-compatible/src/lfx_openai_compatible/discovery.py)
- [Desktop dependency installation](https://docs.langflow.org/install-custom-dependencies)
- [Langflow agent configuration](https://docs.langflow.org/agents)
- [Langflow import/export](https://docs.langflow.org/concepts-flows-import)
- [llama.cpp HTTP server documentation](https://github.com/ggml-org/llama.cpp/tree/master/tools/server)
- [llama.cpp function calling](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)

## 13. Initial Codex task prompt

Paste this into the new Codex environment alongside this document:

> Read this project's requirements and technical plan in full. Treat the two extension packages as independent deliverables. First inspect the repository and its instructions, and identify the exact target Langflow Desktop/Backend/LFX/Python versions. If the version is unavailable, request it from me and do not assume the moving upstream main branch matches my Mac. Investigate the supported provider-only extension mechanism and Desktop wheel installation, then implement the smallest working compatibility spike and record results in docs/compatibility.md. Do not fork Langflow, hardcode provider slots, modify its core or private database, introduce another inference gateway, or store credentials in the repository. Use the phased roadmap and acceptance criteria in this document. Work in small tested commits, explain limitations honestly, and do not mark Desktop compatibility as passed until verified on the actual target application. After the spike, proceed with llama.cpp, the generic registration engine, and the visual provider manager in that order. Keep automatic GitHub agent backup as a later, separate workstream.

## 14. Open decisions and handoff checklist

Before implementation can be certified:

- [ ] User supplies exact Langflow Desktop version; Codex verifies backend/LFX/Python versions.
- [ ] Repository name, visibility and license confirmed; default private until user chooses otherwise.
- [ ] Supported provider registration and stable rename behavior verified in target version.
- [ ] Local-wheel / private-package installation mechanism confirmed on Mac.
- [ ] Visual manager technology chosen by Codex or user; UI must remain local and separate from Langflow's core settings.
- [ ] Confirm available llama.cpp server URL convention and a tool-capable test model; no real key needed for remote development.
- [ ] Decide whether optional embeddings, custom headers, manual model lists and advanced llama.cpp settings are needed beyond the first release.
- [ ] Install and test actual packages on the user's Mac before declaring them ready.

**Definition of done:** Both independently installable packages work together in the target Langflow Desktop installation, expose native named providers with isolated credentials, support tested local and remote model calls, preserve saved-flow provider identity across rename/restore, and have documented, reproducible installation/upgrade/rollback plus automated tests. All unmet or untested requirements are explicitly recorded.
