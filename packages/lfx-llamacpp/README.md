# lfx-llamacpp

Independently installable llama.cpp provider for Aphelion-Works/langflow 1.14.1 (`lfx` 1.14.1).

The package registers one provider, `llama.cpp` (`provider_id` `local.llamacpp`). It talks to a llama.cpp server that is already running. It does not download GGUF models, start the server, or replace the built-in OpenAI and OpenAI Compatible providers.

| Field | Value |
|---|---|
| Distribution | `lfx-llamacpp` |
| Extension id | `lfx-llamacpp` |
| Canonical name | `llama.cpp` |
| `provider_id` | `local.llamacpp` |
| Base URL variable | `LLAMACPP_BASE_URL` |
| API key variable | `LLAMACPP_API_KEY` (optional) |
| Model class | `langchain_openai.ChatOpenAI` |
| `lfx` bound | `>=1.14.0.dev0,<2.0.0` |

On the 1.14.1 provider list the canonical name is `llama.cpp`, which is also the `display_name`. The stable id stays `local.llamacpp`. The fork already registers the `LlamaCpp` icon and prefills `LLAMACPP_BASE_URL` with `http://127.0.0.1:8080/v1`.

## Configure

Set the API root to the server's OpenAI-compatible root, usually a URL that ends in `/v1`:

```text
http://127.0.0.1:8080/v1
```

Port 8080 is only an example. A different port, a remote `https://` host, or a gateway prefix such as `https://gateway.example/team/llama/v1` is a normal configuration. The prefix is kept. A second `/v1` is not added when the root already ends in `/v1`.

Leave the API key empty for a server with authentication disabled. Langflow then sends the non-secret placeholder `Bearer EMPTY`. The process environment's `OPENAI_API_KEY` is not sent. When the server requires a bearer token, save `LLAMACPP_API_KEY` in Langflow's Model providers settings. A key that exists only in the process environment is treated as an operator credential and is not sent to a custom host unless that host is listed in `LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS` (use `http://127.0.0.1` for a plaintext local server).

Literal loopback (`127.0.0.1`, `localhost`, `::1`) is allowed by Langflow's connector SSRF policy. A LAN or other private host has to be listed in `LANGFLOW_SSRF_ALLOWED_HOSTS`. Do not turn SSRF protection off.

The base URL default is `http://127.0.0.1:8080/v1` via manifest `options[0]` with `combobox: true` (editable combobox, same manifest pattern as IBM WatsonX Endpoint URL). That avoids a locked single-option dropdown while still prefilling the local server URL. Activate also uses `options[0]` when it writes the first variable. Core Ollama uses empty `options` and a Desktop-only placeholder instead; see `contrib/langflow-desktop-provider-ui` if you need plain text input with only a grey placeholder.

## Build

From this directory, with the target interpreter:

```bash
python -m pip install build==1.6.1 hatchling==1.31.0
python -m build --wheel --no-isolation --outdir dist
```

Install the wheel into the Langflow 1.14.1 environment with `--no-deps` so the pinned `lfx`, `langflow`, and `langchain-openai` packages stay unchanged. Then restart Langflow so the registry reloads. See `docs/llamacpp.md`.
