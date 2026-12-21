# Milestone 5 — agent backups to Git

**Updated:** 18 December 2026, Europe/London.  
**Target:** Langflow Desktop 1.13.5 backend on loopback (`7860`).

`lfx-agent-backups` exports flows through the supported Langflow HTTP API. It does not open or focus the Desktop application.

## What is backed up

| Content | Location in repo | Notes |
|---|---|---|
| Agent / flow JSON | `flows/*.json` | Normalized via `langflow_sdk` (sorted keys, secrets stripped, volatile UI fields removed) |
| Custom provider definitions | `providers/registry.json` | Optional copy from `~/.langflow/custom-providers/registry.json`; no API keys |

Not backed up: credentials, chat history, memory, databases, uploaded files, or live model traffic. Re-enter credentials after restore.

## Per-project UI

When `lfx-agent-backups` is installed and the fork wiring from
`packages/lfx-agent-backups/contrib/langflow-desktop-agent-backups-ui/README.md`
is applied, each **project** (folder) shows a **Git backup** panel on the flows home,
next to the same export context as the project ZIP download. Settings are stored per
project under `~/.langflow/agent-backups/projects/{project_id}.json`.

API prefix: `/api/v1/extensions/projects/{project_id}/agent-backups*`.

## Setup

```bash
pip install packages/lfx-agent-backups   # or the release wheel
export LANGFLOW_API_URL=http://127.0.0.1:7860
export LANGFLOW_API_KEY=<from Langflow Settings>
```

Verify the backend without the UI:

```bash
langflow-agent-backup doctor
```

## One-way export and Git sync

```bash
langflow-agent-backup sync --repo ~/langflow-agent-git --push
```

- Exports all non-example flows (`get_all=true`).
- Commits only when files change.
- Refuses to commit when the repo has merge conflicts.
- Never force-pushes.

## Restore (explicit)

```bash
langflow-agent-backup restore --source ~/langflow-agent-git/flows
```

Uses `PUT /api/v1/flows/{id}` upsert so stable flow ids are preserved. Use `--dry-run` first.

## Scheduled export (macOS)

Example LaunchAgent: [examples/launchd/com.aphelion.langflow-agent-backup.plist](../examples/launchd/com.aphelion.langflow-agent-backup.plist). It runs `langflow-agent-backup sync` on a timer; logs go to `~/.langflow/logs/`. Adjust paths and ensure `LANGFLOW_API_KEY` is provided via a secure mechanism (not committed to Git).

## Limitations

- Requires a valid API key; read-only flow listing still needs auth on Desktop 1.13.5.
- Git is not a full disaster-recovery backup for Langflow runtime state.
- Agent skills (`lfx-agent-skills`) remain a separate extension (see project addendum).