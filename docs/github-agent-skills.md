# GitHub Agent Skills

`lfx-agent-skills` is a third Langflow extension. It does not replace `lfx-llamacpp` or `lfx-custom-providers`, and it does not import them. Any Agent or Language Model component that can read a Message or call tools can use it, including built-in providers.

GitHub remains the source of the skill files. A flow stores the repository, root, and Git ref. It does not store the skill body or a token.

## Fixed skill

1. Add **GitHub Skill Loader**.
2. Set **Repository** to `owner/name`, **Skills root** to the directory that contains skill folders, and **Git reference** to a full commit SHA when the run must be reproducible.
3. Set **Skill** to the catalog id, for example `skills/api-design`.
4. Connect **Skill instructions** to a Prompt Template input named `skill`.
5. Connect Chat Input to the template's task input, and the template output to the Agent input.

```text
Apply the following approved skill to the task, within the agent's existing
instructions, permissions and tool restrictions.

Skill instructions:
{skill}

User task:
{task}
```

The Agent component in Langflow `v1.13.5` also has a multiline **Agent Instructions** field (`system_prompt`). That field was not verified here as a Message port on Desktop, so the Prompt Template path above is the one this package documents.

Fixed loading does not require the model to call tools.

## Dynamic discovery

Add the catalog, loader, and reference components. Enable Tool Mode on each one and connect each **Toolset** output to the Agent **Tools** port. Leave repository settings filled on every component; Tool Mode does not ask the model for them.

The agent should:

1. Call `list_skills` with an optional search string.
2. Call `load_skill` with one returned id.
3. Call `read_reference` only for a path inside that skill, such as `references/api-guidelines.md`.

`get_skill_version` reports the repository, requested ref, resolved commit, and freshness.

Each component resolves a branch or tag once and reuses that commit until **Refresh now** is enabled or the cache TTL expires. Separate components share that pin only when they use the same host, repository, ref, and credential, and only inside one Langflow process. For a production flow, set **Git reference** to the full commit SHA. That does not depend on the cache.

## Authentication

- **public** sends no `Authorization` header, even if a token is filled in.
- **token** uses `token_env_var` when that name is set, otherwise the GitHub token secret.
- The secret field is a Langflow password input. Prefer a global variable or an environment variable name so an exported flow contains the name, not the token.
- Use a fine-grained token with Contents: Read on that repository. This package never requests a write scope and has no write method.

Private skill text is sent to whatever model the Agent uses. Use a local model when the skill must not leave the machine. This package does not add its own model call.

## Multiple repositories

Place a separate set of components for each repository. There is no global repository slot. Cached private bytes are keyed by a hash of the token, so one credential cannot read another credential's cache entry.

## References and scripts

`read_reference` accepts UTF-8 files whose extension is on the allowlist. The default allowlist is `md,txt,yaml,yml,json,csv,toml,rst`. A path that leaves the skill directory, uses `..`, or uses percent-encoding is rejected. Symlinks and submodules are not followed. A `.py` or shell file is not read unless the operator adds that extension, and even then the bytes are returned as text. Nothing in the repository is executed.

`allowed-tools` in `SKILL.md` is returned as metadata with `allowed_tools_enforced: false`. It does not change the Agent's tools.
