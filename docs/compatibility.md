# Langflow Desktop compatibility (1.13.5)

**Updated:** 18 December 2026, Europe/London.  
**Coding Mini record:** Langflow Desktop `1.13.5`, Desktop venv `/Users/ricardo.work/.langflow/.langflow-venv` (Python 3.13.x, `lfx` 1.13.5, `langflow` 1.13.5, `langchain-openai` 1.4.1).

Milestone 0 detail lives in [milestone-0-compatibility.md](milestone-0-compatibility.md). This file is the release summary for Milestone 4.

## Verified mechanisms

| Topic | Status |
|---|---|
| Provider-only extensions via `langflow.extensions` entry point | Verified on `lfx` 1.13.5 (M0 spike + custom providers) |
| Immutable `provider_id`, canonical `name`, mutable `display_name` | Verified in tests against real `lfx` APIs |
| Install path into Desktop runtime | `langflow-providers install --desktop` targets `~/.langflow/.langflow-venv/bin/python` with `pip install --force-reinstall --no-deps` |
| Backend health without UI interaction | `GET /health` and `GET /api/v1/version` on `http://127.0.0.1:7860` (see `scripts/check_desktop_backend.py`) |
| `~/.langflow/data/requirements.txt` | Present but empty on the Coding Mini; venv pip install is the documented hardening path for these wheels |

## Packages

| Wheel | Purpose |
|---|---|
| `lfx-m0-spike` | Compatibility spike (Milestone 0); optional reference install |
| `lfx-custom-providers` | Generated from a local registry (Milestones 2–3); one wheel per registry hash |

`lfx-llamacpp` is developed on a separate branch ([PR #5](https://github.com/Aphelion-Works/langflow-extensions/pull/5)); install it independently when merged.

## Limits

- Do not assume `requirements.txt` wheel URLs until verified for your Desktop build; prefer the venv pip route above.
- Generated custom-provider wheels must not ship empty provider lists.
- Embeddings and tool calling are not advertised unless explicitly enabled and tested.