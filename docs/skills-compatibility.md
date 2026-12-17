# Skills compatibility

Target recorded from the Mac on 17 December 2026. Source inspection used the matching tag, not the moving main branch.

| Item | Value |
|---|---|
| App | IBM Langflow Desktop at `/Applications/Langflow .app` |
| `CFBundleShortVersionString` | `1.13.5` |
| `CFBundleVersion` | `20261202.3731` |
| `langflow`, `langflow-base`, `lfx` | `1.13.5` |
| Desktop venv Python | `3.13.18` at `~/.langflow/.langflow-venv` |
| Upstream tag | `v1.13.5` (`9988cd26c369ba4522174c670e7a0edaaa9cf393`) |
| Bundle API | `BUNDLE_API_VERSION` 1, manifest `lfx.compat: ["1"]` |

## Decisions taken from that tag

- A manifest may declare one bundle. The four components live in bundle `github_agent_skills`.
- Components subclass `lfx.custom.custom_component.component.Component` and use `lfx.io` inputs and outputs.
- Discovery is the `langflow.extensions` entry point. The installed manifest is `lfx_agent_skills/extension.json`.
- Tool Mode builds one tool per output whose `tool_mode` is true. Every tool on a component receives the same argument schema: the inputs with `tool_mode=True`. `Output.tool_mode` defaults to true, so the Message outputs used for Prompt Template wiring set `tool_mode` false. That is why catalog, loader, reference, and version are separate components. One component would have exposed every agent argument on every action.
- There is no run-scoped context object these components can share. A moving ref is pinned in a process-local cache keyed by host, repository, ref, and credential fingerprint. Production flows should store a full commit SHA in **Git reference**.
- The Agent source has `system_prompt` ("Agent Instructions") as a multiline field. This package does not claim that field accepts a wired Message on Desktop. Use a Prompt Template.

## Recorded on the Desktop interpreter

On 17 December 2026 the wheel was built from branch `cursor/github-agent-skills-d7aa` because `dist/` is not in git. This command exited 0:

```bash
/Users/ricardo.martins/.langflow/.langflow-venv/bin/python3 -m pip install --no-deps /tmp/lfx-agent-skills.cqv8YW/langflow-extensions/packages/lfx-agent-skills/dist/lfx_agent_skills-0.1.0-py3-none-any.whl
```

`Successfully installed lfx-agent-skills-0.1.0`. `lfx` stayed 1.13.5, `langflow` stayed 1.13.5, and `langchain-openai` stayed 1.4.1. The same Python 3.13.18 interpreter then loaded entry point `lfx-agent-skills = lfx_agent_skills` with `discovery_error_count` 0 and bundle `github_agent_skills`. Desktop was not restarted.

## Not verified

- The bundle in the Desktop palette. That needs a restart and the GS-AC checks.
- Whether `~/.langflow/data/requirements.txt` accepts a local wheel path. Milestone 0 left that unverified, so the recorded install used the venv interpreter directly.
- A real public or private GitHub repository, and a real tool-capable model.

`lfx extension validate` (static scan) and the Tool Mode schema test passed against `lfx` 1.13.5 on CPython 3.12.3 in this workspace. That is not the Desktop interpreter. `lfx extension validate --execute-imports` starts `python -I`, which cannot see a `pip install --user` copy of `lfx`. The schema test imported the four components in the interpreter that has `lfx` 1.13.5.

No Langflow file is patched.
