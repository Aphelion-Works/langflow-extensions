# llama.cpp provider (Milestone 1)

Package: `packages/lfx-llamacpp`. Distribution name: `lfx-llamacpp` 0.1.0.

This package is only the dedicated llama.cpp provider. It does not register generic OpenAI-compatible endpoints, and it does not depend on `lfx-m0-spike` or `lfx-agent-skills`.

Target for this package is Aphelion-Works/langflow `main` `aafeb3606cc4257f61fc297f76df3b619b5513d3`:

| Piece | Version |
|---|---|
| Fork Langflow / `lfx` | 1.14.1 |
| `langchain-openai` | 1.4.1 |
| Package `lfx` bound | `>=1.14.0.dev0,<2.0.0` |

An earlier Coding Mini check installed this wheel into IBM Langflow Desktop 1.13.5. That record stays in `docs/llamacpp-smoke-checklist.md` as history. The 1.13.5 bound cannot install on the 1.14.1 fork.

## What it registers

| Field | Value |
|---|---|
| Canonical name (shown in the provider list) | `llama.cpp` |
| `provider_id` | `local.llamacpp` |
| `display_name` | `llama.cpp` |
| Base URL | `LLAMACPP_BASE_URL` |
| API key | `LLAMACPP_API_KEY`, optional, secret |
| Chat class | `ChatOpenAI` |
| Embeddings | not registered |

The provider list paints the canonical `name`. A provider with `variables: []` is listed and then rejected by Activate with `Provider "…" is not supported.` Activate needs a `variable_key`. This provider's first variable is the base URL, so Activate can store it. The base URL opens with default `http://127.0.0.1:8080/v1` through manifest `options[0]` and `combobox: true` (editable combobox; not a locked one-option dropdown). The fork also prefills `LLAMACPP_BASE_URL` with that same default and registers the `LlamaCpp` icon. Core Ollama uses `options: []` plus a hardcoded placeholder for `http://localhost:11434`. That port is not required.

## URL and credentials

- The configured root is the root used for `GET /models` and `POST /chat/completions`.
- A root that already ends in `/v1` is not rewritten to `/v1/v1`. A path prefix in front of `/v1` is kept.
- A value without a scheme, such as `127.0.0.1:8080`, is treated as `http://`.
- `http` and `https` are accepted. Embedded userinfo, fragments, query strings, and `..` path segments are rejected.
- Discovery and validation call Langflow's `ssrf_safe_httpx_get` and do not follow redirects. Inference goes through `ChatOpenAI`, and lfx wraps that client with the connector SSRF transport.
- Loopback literals are allowed by the default connector policy. Other private hosts need `LANGFLOW_SSRF_ALLOWED_HOSTS`. Do not disable SSRF protection.
- An empty API key does not fall back to `OPENAI_API_KEY`. lfx sends `Bearer EMPTY` for an optional key that is unset. A key saved in Langflow's Model providers settings is sent as `LLAMACPP_API_KEY`.
- A key that is present in the process environment is treated as an operator credential. lfx refuses to send it to a non-default endpoint, including `http://127.0.0.1`, unless that host is listed in `LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS`. For a plaintext local server the entry has to include the scheme, for example `http://127.0.0.1`. Prefer storing the key in Langflow's settings instead of the process environment.

## Models, chat, and tools

- Model ids come from the server's `{"data":[{"id":"..."}]}` list. Ids are kept exactly, including slashes. Duplicates keep the first id. At most 500 ids are returned.
- Discovery uses a 5 second timeout and returns no models when the server is down, so one unreachable endpoint does not fail the catalog. Validation uses a 10 second timeout and raises a redacted `ValueError`.
- Temperature and max output tokens are the Language Model component's own fields (`max_tokens`). The provider does not add llama.cpp-specific sampler parameters.
- The Agent component only offers models flagged `tool_calling`. Discovered chat models are flagged so a tool-capable llama.cpp model can be selected. The flag does not mean every model has a tool-aware chat template. A model without that template will not complete a tool call; that is a server/model limitation. Embeddings are not offered.
- When discovery is down, the picker has no rows. A flow can still name a model id: `get_llm` accepts that id and does not require it to be in the live list unless a model-provider policy blocks it. Typing a new id into the picker is not a separate control in this build.

## Install and remove

Build the wheel from `packages/lfx-llamacpp`:

```bash
python -m pip install build==1.6.1 hatchling==1.31.0
python -m build --wheel --no-isolation --outdir dist
```

Install into the Langflow 1.14.1 environment without upgrading its pins:

```bash
python3 -m pip install --no-deps --force-reinstall dist/lfx_llamacpp-0.1.0-py3-none-any.whl
```

Restart Langflow after the install. The backend reads installed extensions at startup.

Remove only this package, then restart:

```bash
python3 -m pip uninstall -y lfx-llamacpp
```

Uninstall does not delete `LLAMACPP_BASE_URL`, `LLAMACPP_API_KEY`, flows, or other providers. Delete those variables in Model providers if you want them gone. There is no previous 0.1.0 wheel to roll back to; uninstall is the rollback for this first release.

The fork already vendors this package as a default dependency. A drop-in wheel still has to satisfy `lfx` 1.14.1.

## Tests

From `packages/lfx-llamacpp`, with `lfx==1.14.1` and `langchain-openai==1.4.1` installed:

```bash
python -m pytest -q
```

The tests use local mock servers only. They do not call a real llama.cpp process or a remote model.

## Live check

AC-01 needs the native `llama.cpp` provider on the 1.14.1 fork, live `/v1/models` discovery, and a real model reply. That live reply is still pending: no llama.cpp server was configured for this update. Mock discovery, chat, streaming, and tool-call tests cover the package against `lfx` 1.14.1. Details are in `docs/llamacpp-smoke-checklist.md`.

## Not in this milestone

Generic multi-provider registration, the visual provider manager, and agent Git backup are later milestones. A live llama.cpp generation check is still a manual smoke item, so AC-01's "real model reply" stays pending until one is available.
