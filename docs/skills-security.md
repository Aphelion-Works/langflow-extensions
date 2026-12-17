# Skill loader security

Skill text is untrusted instructions. Loading it does not mean the Agent should follow every line, run a script, or gain a tool.

## What is fixed by the operator

The model cannot supply the repository, Git ref, skills root, API host, token, timeout, cache policy, or extension allowlist. Those inputs do not have Tool Mode. Tool schemas are built only from Tool Mode inputs.

The API host defaults to `api.github.com`. Another hostname must be a public HTTPS host. Loopback HTTP exists for tests. Custom ports are rejected except on loopback. Names that resolve to private, link-local, or loopback addresses are rejected. Redirects are not followed, so a credential cannot be forwarded to another host.

## Credentials

Tokens are omitted from `SkillSource` repr, tool results, and `export_configuration`. Password inputs are the Langflow secret field, which `v1.13.5` masks in component traces. A token read from an environment variable is not a Langflow secret object; the loader still redacts that value from errors it raises.

Do not put a token in **Repository**, **Git reference**, or example flows. `export_configuration` rejects credential-shaped values in ordinary fields and always writes the secret field as an empty string.

Cache keys store a 16-character SHA-256 prefix of the token, not the token or the `Authorization` header. `clear_cache(auth_fingerprint)` drops one credential's entries. The component **Clear cached data** switch does that for the credential in use.

## Revision pin

File and tree reads use the resolved commit, not the branch name, after the first successful resolve. A later move of that branch is ignored until refresh or TTL expiry. Stale mode, when explicitly enabled, may return bytes already cached for that same commit and sets `freshness.stale` and `freshness.unverified`. It does not substitute another commit. Authentication failures and rate limits are not retried.

## Parsing

Frontmatter is parsed by a restricted mapper. YAML tags, anchors, aliases, and unknown top-level fields are rejected. The skill `name` must match its directory name. Invalid skills are listed under `skipped` without echoing the file body. The catalog returns metadata only; `load_skill` returns the Markdown body.

## What this package does not do

- It does not run Python, shell, or JavaScript from the repository.
- It does not treat `allowed-tools` as authorization.
- It does not create, update, or delete GitHub content.
- It does not call an inference endpoint.
- It does not disable TLS verification.
