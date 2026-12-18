# Milestone 3 — visual provider manager

**Updated:** 18 December 2026, Europe/London.  
**Target:** Langflow Desktop 1.13.5 on the Coding Mini (`lfx` 1.13.5).

The loopback manager sits on top of the Milestone 2 registry and CLI in `lfx-custom-providers`. It does not relay inference traffic and does not store API keys.

## Start the UI

```bash
langflow-providers serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/` in a browser on this machine. The server binds to loopback only. Form posts require a CSRF token.

## What you can do in the UI

- List providers with display name, immutable id, and canonical name.
- Add a provider (optional base URL; keys stay in Langflow credentials).
- Edit display name and base URL without changing id, canonical name, or variable keys.
- Remove a provider after explicit confirmation (credentials are not deleted).
- Export or import schema-versioned JSON without secrets.
- Preview and build a wheel, then install it into the Desktop venv with explicit confirmation.
- Read diagnostics: target `lfx` version, Desktop Python path, installed package version, wheel validation, and pending-restart state.

Installing or rebuilding does **not** quit Langflow Desktop. Restart Desktop yourself after install so new providers load. Desktop checks use the HTTP API and logs only; the app is not brought to the front.

## Rollback

The previous wheel is moved to `packages/lfx-custom-providers/dist/rollback/` before each build. Reinstall from that directory if you need to roll back.