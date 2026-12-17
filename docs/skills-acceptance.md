# Skills acceptance

Automated checks below were run in this workspace. Desktop rows stay **pending** until they are run on the Mac.

## Automated

| Check | Result |
|---|---|
| Parser, path policy, host policy, export redaction, cache isolation | Passed by `pytest` on the workspace Python. See the CI run for the GitHub-hosted result. |
| Mock GitHub: catalog, fixed prompt, dynamic list/load/reference, branch pin, two private tokens, 401, 429, redirect, timeout, symlink, script rejection, stale same-commit result, truncated tree | Passed in `tests/integration/test_mock_github_flows.py`. No real token and no external network. |
| Package does not depend on `lfx-llamacpp` or `lfx-custom-providers` | Passed by the dependency declaration. Those packages are not in this branch. |
| Example flows contain no token and no private skill body | Passed by `tests/integration/test_package_contract.py`. |
| Tool Mode argument schema on `lfx` 1.13.5 | Passed locally on CPython 3.12.3 with `lfx` 1.13.5. `list_skills`, `load_skill`, `read_reference`, and `get_skill_version` expose only their agent arguments. CI repeats this on Python 3.13. |
| `lfx extension validate` | Passed locally: `validate: ok (5 file(s) scanned)` for `packages/lfx-agent-skills/src/lfx_agent_skills`. |
| Wheel contents | Passed locally. `lfx_agent_skills-0.1.0-py3-none-any.whl` contains `extension.json`, the four components, and the `langflow.extensions` entry point. |
| Desktop palette, private GitHub, and a live model | Pending. |

## Desktop

Run the wheel install from `packages/lfx-agent-skills/README.md`, reopen IBM Langflow Desktop `1.13.5` (`CFBundleVersion` `20261202.3731`), and use Python `3.13.18` at `~/.langflow/.langflow-venv`.

| ID | Status | What is still required |
|---|---|---|
| GS-AC-01 | Pending | Components appear in the palette after the venv install command. |
| GS-AC-02 | Pending | A real public repository lists skills and the fixed loader returns the selected instructions. |
| GS-AC-03 | Pending | A real read-only private token works, and the token is absent from agent output, logs, and exported JSON. |
| GS-AC-04 | Pending | The loaded Markdown changes an agent reply on Desktop. |
| GS-AC-05 | Pending | A tool-capable model lists a skill, loads it, and reads one reference. |
| GS-AC-06 | Pending | On Desktop, a skill and its reference stay on one commit after the branch moves. The mock test of this behavior passed. |
| GS-AC-07 | Pending | On Desktop, the agent cannot leave the skill directory, run a repository script, or change the host. The mock and schema tests cover the same rules off Desktop. |
| GS-AC-08 | Pending | A failed skill request on Desktop leaves an unrelated agent usable. |
| GS-AC-09 | Pending | The loader is used with a stock model and, when those packages exist, with `lfx-llamacpp` and `lfx-custom-providers`. |
| GS-AC-10 | Pending | Import the reference flows, re-enter credentials, and confirm the pinned SHA. The JSON files are field references, not a Desktop export. |
| GS-AC-11 | Pending on Desktop | Uninstall this wheel and confirm the other extensions are unchanged. The package metadata already has no dependency on them. |

Exact install command, still pending:

```bash
~/.langflow/.langflow-venv/bin/python -m pip install --no-deps "/ABSOLUTE/PATH/lfx_agent_skills-0.1.0-py3-none-any.whl"
```
