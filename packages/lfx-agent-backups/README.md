# lfx-agent-backups

Milestone 5: export Langflow agent flows to a private Git repository without credentials, chat history, or memory.

```bash
export LANGFLOW_API_URL=http://127.0.0.1:7860
export LANGFLOW_API_KEY=...   # from Langflow settings; never commit this

langflow-agent-backup export --dest ./backup/flows
langflow-agent-backup sync --repo ./backup-repo --push
langflow-agent-backup restore --source ./backup/flows --dry-run
langflow-agent-backup doctor
```

Provider registry JSON (non-secret) is copied separately under `providers/` when you sync. Git commits happen only when exports change. The tool never force-pushes.

See [docs/agent-backups.md](../../docs/agent-backups.md).

Per-project **Git backup** UI is in `contrib/langflow-desktop-agent-backups-ui/` (fork
wiring in README there). There is no global Settings screen entry point.