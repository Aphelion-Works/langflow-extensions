# lfx-agent-skills

Independently installable Langflow 1.13 component bundle. It discovers [Agent Skills](https://agentskills.io/specification) in a GitHub repository and loads the selected `SKILL.md` plus allowlisted text references.

The package does not execute repository scripts, does not grant tools from `allowed-tools`, and does not call a model provider.

## Components

| Component | Tool | What the agent may pass |
|---|---|---|
| GitHub Skills Catalog | `list_skills` | Optional search text |
| GitHub Skill Loader | `load_skill` | Skill id from the catalog |
| GitHub Skill Reference | `read_reference` | Skill id and a relative text path |
| GitHub Skill Version | `get_skill_version` | Optional skill id |

Repository, Git ref, skills root, API host, and credentials stay on the component. They are not tool arguments.

Stable ids, after install into the official slot:

- `ext:github_agent_skills:GitHubSkillsCatalogComponent@official`
- `ext:github_agent_skills:GitHubSkillLoaderComponent@official`
- `ext:github_agent_skills:GitHubSkillReferenceComponent@official`
- `ext:github_agent_skills:GitHubSkillVersionComponent@official`

## Desktop install

This command was not run in these tests. Run it on the Mac, then quit and reopen IBM Langflow Desktop:

```bash
~/.langflow/.langflow-venv/bin/python -m pip install --no-deps "/ABSOLUTE/PATH/lfx_agent_skills-0.1.0-py3-none-any.whl"
```

`--no-deps` keeps the Desktop copy of `lfx` 1.13.5 in place. The wheel's only runtime dependency is that already installed `lfx`.

Remove only this package with:

```bash
~/.langflow/.langflow-venv/bin/python -m pip uninstall -y lfx-agent-skills
```

Build the wheel from this repository:

```bash
python -m pip install build
python -m build packages/lfx-agent-skills
```

The wheel name is `lfx_agent_skills-0.1.0-py3-none-any.whl`.

## Tests

From the repository root, with `pytest` installed:

```bash
python -m pytest
```

Mock GitHub tests do not use real tokens or the network. See `docs/skills-acceptance.md` for what is still pending on the Mac.
