# Implementation tracker

This branch adds `lfx-agent-skills` only. Provider Milestone 0 remains on `cursor/milestone-0-compatibility-4f49` and pull request 1. That branch was not changed here.

| Workstream | State |
|---|---|
| Provider Milestone 0 | Recorded on pull request 1. Not passed. Not continued in this branch. |
| `lfx-llamacpp` and `lfx-custom-providers` | Not started. Requirements are unchanged. |
| Agent definition backup | Separate later workstream. Not started. |
| GS-0 compatibility | Tag `v1.13.5` inspected. Bundle and Tool Mode shape chosen from that source. The Desktop venv install is recorded in `docs/skills-acceptance.md`. |
| GS-1 client, parser, catalog | Implemented. Mock tests pass. |
| GS-2 components and tool contracts | Implemented. Schema test runs when `lfx` 1.13.5 imports. |
| GS-3 cache, path policy, export redaction | Implemented and covered by unit and mock tests. |
| GS-4 Desktop release | Wheel build is in CI. The Mac venv install of `lfx-agent-skills` 0.1.0 exited 0 and discovery found bundle `github_agent_skills`. GS-AC-01 through GS-AC-11 stay pending because Desktop was not restarted. |

The skills package can be installed without the provider packages. A delay in the provider manager does not block this package.
