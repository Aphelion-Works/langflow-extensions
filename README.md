# langflow-extensions

Independently installable extensions for IBM Langflow Desktop 1.13.5.

Requirements: [docs/Langflow_Extensions_Project_Brief.md](docs/Langflow_Extensions_Project_Brief.md).

Milestone 0 compatibility notes: [docs/milestone-0-compatibility.md](docs/milestone-0-compatibility.md).

| Package | Purpose | In this branch |
|---|---|---|
| `lfx-m0-spike` | Milestone 0 provider compatibility spike | On main. The wheel is installed in the Desktop venv. UI confirmation is pending. |
| `lfx-llamacpp` | llama.cpp model provider | Not started. Requirements are unchanged. |
| `lfx-custom-providers` | Multiple OpenAI-compatible providers | Not started. Requirements are unchanged. |
| `lfx-agent-skills` | Discover and load GitHub Agent Skills | Implemented. Desktop venv install recorded. UI acceptance is pending. |

Milestone 0 spike: [packages/lfx-m0-spike](packages/lfx-m0-spike/README.md).

Install and test `lfx-agent-skills` from [packages/lfx-agent-skills/README.md](packages/lfx-agent-skills/README.md). Usage, security, compatibility, and the acceptance checklist are in `docs/`.
