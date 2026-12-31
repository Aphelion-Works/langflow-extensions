# Langflow compatibility (1.14.1)

**Updated:** 31 December 2026, Europe/London.  
**Target:** Aphelion-Works/langflow `main` `aafeb3606cc4257f61fc297f76df3b619b5513d3` (`lfx` 1.14.1, `langchain-openai` 1.4.1).

Milestone 0 detail lives in [milestone-0-compatibility.md](milestone-0-compatibility.md). That record is the original Desktop 1.13.5 spike. This file is the current custom-providers release summary.

## Verified mechanisms

| Topic | Status |
|---|---|
| Provider-only extensions via `langflow.extensions` entry point | Custom-provider package tests run against `lfx` 1.14.1 |
| Immutable `provider_id`, canonical `name`, mutable `display_name` | Verified in tests against real `lfx` APIs |
| Install path into the Langflow runtime | `langflow-providers install --desktop` targets `~/.langflow/.langflow-venv/bin/python` with `pip install --force-reinstall --no-deps` |
| Backend health without UI interaction | `GET /health` and `GET /api/v1/version` on `http://127.0.0.1:7860` (see `scripts/check_desktop_backend.py`) |
| Native Model providers UI on the merged fork | Not re-run after the fork merge: protocol, hidden base URL, optional blank key, connection error on failed save, models list and flows |

## Packages

| Wheel | Purpose |
|---|---|
| `lfx-m0-spike` | Compatibility spike (Milestone 0); optional reference install |
| `lfx-custom-providers` | Generated from a local registry (Milestones 2–3); one wheel per registry hash. Bound: `lfx>=1.14.0.dev0,<2.0.0` |

`lfx-llamacpp` is developed on a separate branch ([PR #5](https://github.com/Aphelion-Works/langflow-extensions/pull/5)); install it independently when merged.

## Limits

- Do not assume `requirements.txt` wheel URLs until verified for your Langflow build; prefer the venv pip route above.
- Generated custom-provider wheels must not ship empty provider lists.
- Embeddings and tool calling are not advertised unless explicitly enabled and tested.
- Manager Save writes wheels next to the registry, not into the installed package tree. `package_root()` walks parents for `pyproject.toml` so a source checkout still resolves.
