# Langflow Desktop: Agent backups settings UI

This folder mirrors the **Custom model providers** integration pattern. The Python
package (`lfx-agent-backups`) ships the API router and registers the settings screen
entry point. The React page lives in the Langflow fork until upstream accepts a
generic extension bundle for UI.

## Fork wiring (required for preview / Desktop)

1. **Mount the API** in `src/backend/base/langflow/api/v1/extensions.py`:

   ```python
   try:
       from lfx_agent_backups.api import router as agent_backups_router
   except ImportError:
       agent_backups_router = None

   if agent_backups_router is not None:
       router.include_router(agent_backups_router)
   ```

   Routes are then available at `/api/v1/extensions/agent-backups*`.

2. **Copy the React files** from this directory into the fork frontend:

   - `AgentBackupsSettingsPage/index.tsx` →
     `src/frontend/src/pages/SettingsPage/pages/AgentBackupsSettingsPage/index.tsx`
   - `use-agent-backups.ts` →
     `src/frontend/src/controllers/API/queries/extensions/use-agent-backups.ts`

3. **Register the native screen** in
   `src/frontend/src/pages/SettingsPage/pages/ExtensionSettingsScreenPage/index.tsx`:

   ```tsx
   import AgentBackupsSettingsPage from "@/pages/SettingsPage/pages/AgentBackupsSettingsPage";

   if (screenId === "agent-backups" && !isLoading && screen) {
     return <AgentBackupsSettingsPage />;
   }
   ```

4. **Locale strings** — merge `en.json.snippet` into
   `src/frontend/src/locales/en.json`.

5. **Install the wheel** into the Langflow Python environment and restart the
   backend so `langflow.extension_settings_screens` lists **Agent backups**.

## Settings URL

`/settings/ext/agent-backups`

## Server note

`POST …/sync` and `…/restore` use the same HTTP export path as the CLI. The
Langflow server process needs `LANGFLOW_API_KEY` set (same as scheduled
`launchd` sync).