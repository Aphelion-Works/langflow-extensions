# Desktop acceptance checklist (AC-01 – AC-10)

**Environment:** Coding Mini, IBM Langflow Desktop 1.13.5, venv `/Users/ricardo.work/.langflow/.langflow-venv`.  
**Recorded:** 18 December 2026, Europe/London.  
**Method:** API and logs where noted; no requirement to focus the Desktop window.

| ID | Scenario | Status | Evidence |
|---|---|---|---|
| AC-01 | Install llama.cpp extension only | **Skipped** | Package on PR #5; not in this release branch stack |
| AC-02 | Generic extension with two entries | **Partial** | Example registry in `examples/providers.example.json`; wheel build tested in CI; live picker not checked this run |
| AC-03 | Two agents, different endpoints | **Pending** | Requires installed wheel + flow run; use `examples/flows/fictional-two-providers.flow.json` after credentials entered |
| AC-04 | Rename in manager | **Pending** | Covered by automated rename/reimport tests on `lfx` 1.13.5; Desktop UI not exercised |
| AC-05 | More than two entries | **Partial** | Automated tests cover 20 providers; Desktop picker not exercised |
| AC-06 | Offline/error behavior | **Partial** | Mock server tests; one dead endpoint beside live peer |
| AC-07 | Restart and upgrade | **Pending** | Manual restart after pip install |
| AC-08 | Restore on clean install | **Pending** | Export/import documented; manual credential re-entry required |
| AC-09 | Rollback/uninstall | **Partial** | Documented in [macos-desktop-install.md](macos-desktop-install.md); rollback wheel directory on build |
| AC-10 | Tool calling | **Skipped** | Not advertised for generic custom providers |

## Automated backend gate (this machine)

Command: `python scripts/check_desktop_backend.py --api-base http://127.0.0.1:7860`

- **Pass** when the backend is running: `backend_version=1.13.5`, `health={"status":"ok"}`.
- Does not satisfy AC-01–AC-10 alone; update this table after manual Desktop scenarios.