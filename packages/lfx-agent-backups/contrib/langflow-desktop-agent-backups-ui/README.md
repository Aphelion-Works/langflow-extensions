# Langflow Desktop: per-project agent backup UI

Backup settings and **Sync now** / restore live on each **project** (folder), not under global
Settings. Place the panel on the project flows home beside the same export surface users already
use (project ZIP download from the sidebar **Download** action, or the flows toolbar).

The Python package (`lfx-agent-backups`) exposes a FastAPI router only — no
`langflow.extension_settings_screens` entry point.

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

   Routes are under `/api/v1/extensions/projects/{project_id}/agent-backups*`.

2. **Copy the React files** into the fork frontend:

   - `ProjectAgentBackupPanel/index.tsx` →
     `src/frontend/src/components/extensions/ProjectAgentBackupPanel/index.tsx`
   - `use-agent-backups.ts` →
     `src/frontend/src/controllers/API/queries/extensions/use-agent-backups.ts`

3. **Show the panel on the project flows home** (next to export context), e.g. in
   `src/frontend/src/pages/MainPage/pages/homePage/index.tsx` inside the flows tab,
   immediately below `HeaderComponent`:

   ```tsx
   import ProjectAgentBackupPanel from "@/components/extensions/ProjectAgentBackupPanel";

   {flowType === "flows" && currentFolderId ? (
     <ProjectAgentBackupPanel projectId={currentFolderId} />
   ) : null}
   ```

   Optional: add a **Git backup…** entry beside **Download** in
   `src/frontend/src/components/core/folderSidebarComponent/components/sideBarFolderButtons/components/select-options.tsx`
   that navigates to the project and scrolls to `data-testid="project-agent-backups-panel"`.

4. **Remove** any prior **Settings → Agent backups** wiring:

   - Delete `AgentBackupsSettingsPage` and the `screenId === "agent-backups"` branch in
     `ExtensionSettingsScreenPage`.
   - Stop listing **Agent backups** from `langflow.extension_settings_screens` (removed in
     `lfx-agent-backups` 0.1.0+).

5. **Locale strings** — merge `en.json.snippet` into `src/frontend/src/locales/en.json`.

6. **Install the wheel** into the Langflow Python environment and restart the backend.

## Where controls appear

- **UI:** Project flows home for folder `{projectId}` (route like `/folder/{folderId}` or the
  default collection), panel test id `project-agent-backups-panel`.
- **API:** `GET|PUT /api/v1/extensions/projects/{project_id}/agent-backups`,
  `GET …/status`, `POST …/sync`, `POST …/restore?dry_run=`.

## Server note

Sync and restore export **only flows in this project** (`folder_id` match). The Langflow server
process needs `LANGFLOW_API_KEY` set (same as the CLI).