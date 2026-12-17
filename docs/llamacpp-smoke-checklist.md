# llama.cpp Desktop smoke checklist

Target: IBM Langflow Desktop 1.13.5 on this Coding Mini. Package: `lfx-llamacpp` 0.1.0.

Fill the result column after the install check. Do not treat a mock-server test as a live llama.cpp generation.

| ID | Check | Result |
|---|---|---|
| M1-01 | Wheel installs into `~/.langflow/.langflow-venv` and does not change `langflow`, `lfx`, or `langchain-openai` | |
| M1-02 | `lfx extension validate` passes for the installed manifest | |
| M1-03 | After Desktop restart, `GET /api/v1/models/providers` includes `llama.cpp` | |
| M1-04 | Model providers picker shows `llama.cpp` | |
| M1-05 | Activate stores `LLAMACPP_BASE_URL` instead of the Milestone 0 "not supported" toast | |
| M1-06 | Built-in providers, including OpenAI Compatible, are still present | |
| M1-07 | Live llama.cpp discovery and a generated reply | Pending until a server URL is available |
| M1-08 | Live tool call on a tool-capable model and chat template | Pending until that model is available |

AC-02 through AC-09 in the project brief belong to later milestones. AC-01 is M1-03 through M1-07. AC-10 is M1-08.
