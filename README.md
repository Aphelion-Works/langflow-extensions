# langflow-extensions

Requirements: [docs/Langflow_Extensions_Project_Brief.md](docs/Langflow_Extensions_Project_Brief.md).

Milestone 0 compatibility notes: [docs/milestone-0-compatibility.md](docs/milestone-0-compatibility.md).

Milestone 0 spike: [packages/lfx-m0-spike](packages/lfx-m0-spike/README.md). The wheel is installed in the Desktop venv. UI confirmation is pending.

Milestone 1 llama.cpp provider: [packages/lfx-llamacpp](packages/lfx-llamacpp/README.md). The package targets Aphelion-Works/langflow 1.14.1 (`lfx>=1.14.0.dev0,<2.0.0`). Install and runtime notes are in [docs/llamacpp.md](docs/llamacpp.md). AC-01 live discovery and a real model reply are still pending.

Milestone 4 Desktop hardening (shared tooling, not an extension): [docs/compatibility.md](docs/compatibility.md), [macos-desktop-install.md](docs/macos-desktop-install.md), [desktop-acceptance-checklist.md](docs/desktop-acceptance-checklist.md). Example registry: [examples/providers.example.json](examples/providers.example.json). Backend check: `python scripts/check_desktop_backend.py`.