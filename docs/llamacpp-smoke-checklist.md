# llama.cpp Desktop smoke checklist

Target: IBM Langflow Desktop 1.13.5 on this Coding Mini (`/Applications/Langflow .app`). Package: `lfx-llamacpp` 0.1.0. Checked 17 December 2026, about 18:37 Europe/London.

The wheel was installed with `--no-deps` into `/Users/ricardo.work/.langflow/.langflow-venv`. `langflow` 1.13.5, `lfx` 1.13.5, and `langchain-openai` 1.4.1 were unchanged. `lfx-m0-spike` 0.1.0 and `lfx-agent-skills` 0.1.0 stayed installed. `~/.langflow/data/requirements.txt` is empty and was not edited.

IBM Langflow Desktop was quit and opened again. No other application was quit. `GET /health` returned `{"status":"ok"}`.

| ID | Check | Result |
|---|---|---|
| M1-01 | Wheel installs into the Desktop venv and does not change the pins | Pass. Only `lfx-llamacpp` 0.1.0 was installed. |
| M1-02 | `lfx extension validate` passes | Pass. `provider_id` `local.llamacpp`, `live` true. |
| M1-03 | After restart, the running backend lists `llama.cpp` | Pass. `GET /api/v1/models` includes provider `llama.cpp`, `provider_id` `local.llamacpp`, variables `LLAMACPP_BASE_URL` and `LLAMACPP_API_KEY`. `GET /api/v1/models/providers` includes the name. `GET /api/v1/model-provider-policy` registers `local.llamacpp`. |
| M1-04 | Model providers picker shows `llama.cpp` | The picker reads `GET /api/v1/models`, and that payload includes `llama.cpp`. The Desktop webview did not expose its inner controls, so the painted row was not clicked. |
| M1-05 | Activate stores the base URL | Not clicked. The same payload includes `variable_key` `LLAMACPP_BASE_URL` with initial option `http://127.0.0.1:8080/v1`. Milestone 0 failed Activate because its variable list was empty. No variable was written into the Desktop database during this check. |
| M1-06 | Built-in providers remain | Pass. OpenAI, OpenAI Compatible, Ollama, Anthropic, and M0 Compat Spike are still listed. |
| M1-07 | Live llama.cpp discovery and a generated reply | Pending. No llama.cpp server was configured for this run. |
| M1-08 | Live tool call on a tool-capable model | Pending. Same reason as M1-07. Mock-server tool-call tests passed. |

AC-02 through AC-09 in the project brief belong to later milestones. AC-01's registration half is M1-03 and M1-04. A real model reply is M1-07 and is still pending. AC-10 is M1-08.
