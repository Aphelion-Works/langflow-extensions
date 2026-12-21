# llama.cpp provider (Milestone 1)

Package: `packages/lfx-llamacpp`. Distribution name: `lfx-llamacpp` 0.1.0.

This package is only the dedicated llama.cpp provider. It does not register generic OpenAI-compatible endpoints, and it does not depend on `lfx-m0-spike` or `lfx-agent-skills`.

Target exercised on this Coding Mini:

| Piece | Version |
|---|---|
| Langflow Desktop | 1.13.5 (`CFBundleVersion` 20261202.3731) |
| `langflow` / `lfx` | 1.13.5 |
| `langchain-openai` | 1.4.1 |
| Desktop venv | `/Users/ricardo.work/.langflow/.langflow-venv` |

## What it registers

| Field | Value |
|---|---|
| Canonical name (shown in the Desktop provider list) | `llama.cpp` |
| `provider_id` | `local.llamacpp` |
| `display_name` | `llama.cpp` |
| Base URL | `LLAMACPP_BASE_URL` |
| API key | `LLAMACPP_API_KEY`, optional, secret |
| Chat class | `ChatOpenAI` |
| Embeddings | not registered |

Desktop 1.13.5 paints the canonical `name` in Model providers. Milestone 0 showed that a provider with `variables: []` is listed and then rejected by Activate with `Provider "…" is not supported.` Activate needs a `variable_key`. This provider's first variable is the base URL, so Activate can store it. The base URL opens with default `http://127.0.0.1:8080/v1` through manifest `options[0]` and `combobox: true` (editable combobox; not a locked one-option dropdown). Core Ollama uses `options: []` plus a hardcoded Desktop placeholder for `http://localhost:11434`. That port is not required.

## URL and credentials

- The configured root is the root used for `GET /models` and `POST /chat/completions`.
- A root that already ends in `/v1` is not rewritten to `/v1/v1`. A path prefix in front of `/v1` is kept.
- A value without a scheme, such as `127.0.0.1:8080`, is treated as `http://`.
- `http` and `https` are accepted. Embedded userinfo, fragments, query strings, and `..` path segments are rejected.
- Discovery and validation call Langflow's `ssrf_safe_httpx_get` and do not follow redirects. Inference goes through `ChatOpenAI`, and lfx wraps that client with the connector SSRF transport.
- Loopback literals are allowed by the default connector policy. Other private hosts need `LANGFLOW_SSRF_ALLOWED_HOSTS`. Do not disable SSRF protection.
- An empty API key does not fall back to `OPENAI_API_KEY`. lfx sends `Bearer EMPTY` for an optional key that is unset. A key saved in Langflow's Model providers settings is sent as `LLAMACPP_API_KEY`.
- A key that is present in the Desktop process environment is treated as an operator credential. lfx refuses to send it to a non-default endpoint, including `http://127.0.0.1`, unless that host is listed in `LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS`. For a plaintext local server the entry has to include the scheme, for example `http://127.0.0.1`. Prefer storing the key in Langflow's settings instead of the process environment.

## Models, chat, and tools

- Model ids come from the server's `{"data":[{"id":"..."}]}` list. Ids are kept exactly, including slashes. Duplicates keep the first id. At most 500 ids are returned.
- Discovery uses a 5 second timeout and returns no models when the server is down, so one unreachable endpoint does not fail the catalog. Validation uses a 10 second timeout and raises a redacted `ValueError`.
- Temperature and max output tokens are the Language Model component's own fields (`max_tokens`). The provider does not add llama.cpp-specific sampler parameters.
- The Agent component only offers models flagged `tool_calling`. Discovered chat models are flagged so a tool-capable llama.cpp model can be selected. The flag does not mean every model has a tool-aware chat template. A model without that template will not complete a tool call; that is a server/model limitation. Embeddings are not offered.
- When discovery is down, the Desktop picker has no rows. A flow can still name a model id: `get_llm` accepts that id and does not require it to be in the live list unless a model-provider policy blocks it. Typing a new id into the picker is not a separate control in this Desktop build.

## Install and remove

Build the wheel from `packages/lfx-llamacpp`:

```bash
python -m pip install build==1.6.1 hatchling==1.31.0
python -m build --wheel --no-isolation --outdir dist
```

Install into the Desktop venv without upgrading its pins:

```bash
/Users/ricardo.work/.langflow/.langflow-venv/bin/python3 -m pip install --no-deps --force-reinstall dist/lfx_llamacpp-0.1.0-py3-none-any.whl
```

Quit and reopen IBM Langflow Desktop (`/Applications/Langflow .app`). The backend reads the venv only at startup.

Remove only this package, then reopen Desktop:

```bash
/Users/ricardo.work/.langflow/.langflow-venv/bin/python3 -m pip uninstall -y lfx-llamacpp
```

Uninstall does not delete `LLAMACPP_BASE_URL`, `LLAMACPP_API_KEY`, flows, or other providers. Delete those variables in Model providers if you want them gone. There is no previous 0.1.0 wheel to roll back to; uninstall is the rollback for this first release.

## Tests

From `packages/lfx-llamacpp`, with `lfx==1.13.5` and `langchain-openai==1.4.1` installed:

```bash
python -m pytest -q
```

The tests use local mock servers only. They do not call a real llama.cpp process or a remote model.

## Desktop check on this Coding Mini

17 December 2026, about 18:37 Europe/London. The wheel was installed with `--no-deps` into `/Users/ricardo.work/.langflow/.langflow-venv`. The pins stayed at `langflow` 1.13.5, `lfx` 1.13.5, and `langchain-openai` 1.4.1. Desktop was quit and reopened. The running backend's `GET /api/v1/models` list, which is the payload the Model providers picker reads, includes `llama.cpp` (`local.llamacpp`) with `LLAMACPP_BASE_URL` and `LLAMACPP_API_KEY`. OpenAI Compatible and the other stock providers are still there. Activate was not clicked, and no provider variable was written. A live llama.cpp server was not configured, so a real generation reply is still pending. Details are in `docs/llamacpp-smoke-checklist.md`.

## Not in this milestone

Generic multi-provider registration, the visual provider manager, and agent Git backup are later milestones. A live llama.cpp generation check is still a manual smoke item: no llama.cpp server URL was configured for this run, so AC-01's "real model reply" stays pending until one is available. Registration on Desktop is recorded in `docs/llamacpp-smoke-checklist.md` after the install check.
