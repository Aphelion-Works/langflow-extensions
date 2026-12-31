# llama.cpp smoke checklist

Target: Aphelion-Works/langflow `main` `aafeb3606cc4257f61fc297f76df3b619b5513d3` (`langflow` / `lfx` 1.14.1, `langchain-openai` 1.4.1). Package: `lfx-llamacpp` 0.1.0 with bound `lfx>=1.14.0.dev0,<2.0.0`.

This checklist is the 1.14.1 release line. AC-01 is live discovery and a real model reply. That reply is still unverified.

| ID | Check | Result |
|---|---|---|
| M1-01 | Wheel installs into an `lfx` 1.14.1 environment and does not require the 1.13.5 bound | Pass on Linux. The wheel requires `lfx>=1.14.0.dev0,<2.0.0` and installed beside fork `lfx` 1.14.1 from `aafeb360`. The old `<1.14` bound rejects 1.14.1. |
| M1-02 | `lfx extension validate` passes on `lfx` 1.14.1 | Pass. Fork `lfx` 1.14.1 reported `ok` with `provider_id` `local.llamacpp`. Package tests: 76 passed. |
| M1-03 | The running 1.14.1 backend lists `llama.cpp` | Not re-run on the fork UI after `aafeb360`. Fork `main` already vendors this provider. |
| M1-04 | Model providers picker shows `llama.cpp` | Not re-run on the fork UI after `aafeb360`. |
| M1-05 | Activate stores the base URL | Not re-run. Manifest still sets `LLAMACPP_BASE_URL` with initial option `http://127.0.0.1:8080/v1`. The fork prefills that URL. |
| M1-06 | Built-in providers remain | Package tests still load `llama.cpp` beside stock OpenAI / Ollama metadata. Live fork picker not re-run. |
| M1-07 | Live llama.cpp discovery and a generated reply | **Pending.** No llama.cpp server was configured for this run. AC-01 stays unverified. |
| M1-08 | Live tool call on a tool-capable model | **Pending.** Same reason as M1-07. Mock-server tool-call tests cover the package path. |

AC-02 through AC-09 in the project brief belong to later milestones. AC-01's registration half is M1-03 and M1-04. A real model reply is M1-07 and is still pending. AC-10 is M1-08.

## Earlier Desktop 1.13.5 record

17 December 2026, about 18:37 Europe/London, on the Coding Mini. The wheel was installed with `--no-deps` into `/Users/ricardo.work/.langflow/.langflow-venv`. `langflow` 1.13.5, `lfx` 1.13.5, and `langchain-openai` 1.4.1 were unchanged. After restart, `GET /api/v1/models` listed `llama.cpp` / `local.llamacpp`. Activate was not clicked. No live llama.cpp server was configured, so a real generation reply was already pending then. That 1.13.5 install does not certify the 1.14.1 fork.
