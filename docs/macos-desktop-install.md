# macOS Langflow Desktop install and upgrade

**Target:** IBM Langflow Desktop 1.13.5 on the Coding Mini.  
**Runtime:** `~/.langflow/.langflow-venv` (not the Python tree inside the `.app` bundle).

## Install custom providers (generated wheel)

1. Register providers with the CLI or loopback manager (`langflow-providers serve`).
2. Build: `langflow-providers build` (or **Apply / build** in the manager).
3. Install into the Desktop venv:

   ```bash
   langflow-providers install --desktop --wheel packages/lfx-custom-providers/dist/lfx_custom_providers-*.whl
   ```

4. Restart Langflow Desktop so the extension loads. Install does not quit the app.

Use `--dry-run` on install to print the pip command without changing the venv.

## Install Milestone 0 spike (optional)

```bash
python -m pip install --force-reinstall --no-deps packages/lfx-m0-spike/dist/lfx_m0_spike-*.whl
```

Run the build from `packages/lfx-m0-spike` or use release artifacts (see [Release builds](#release-builds)).

## Backup before changes

- Copy `~/.langflow/custom-providers/registry.json` and its `.bak` sibling.
- Note installed wheel names under `packages/lfx-custom-providers/dist/` and `dist/rollback/`.
- Do not copy Langflow databases or credential stores into Git.

## `requirements.txt`

Upstream docs describe `~/.langflow/data/requirements.txt` with `package==version` lines applied on restart. On the Coding Mini this file is empty and wheels are installed with pip into the Desktop venv. If you add lines there, keep unrelated entries intact.

## Verification (no UI focus)

```bash
python scripts/check_desktop_backend.py --api-base http://127.0.0.1:7860
```

Expect `backend_version=1.13.5` and `health={"status":"ok"}` when the backend is running. This script does not activate or focus the Desktop app.

## Uninstall

```bash
~/.langflow/.langflow-venv/bin/python -m pip uninstall -y lfx-custom-providers
~/.langflow/.langflow-venv/bin/python -m pip uninstall -y lfx-m0-spike
```

Removing the package does not delete registry JSON or Langflow variables. Restart Desktop after uninstall.

## Release builds

Tagged releases and CI produce wheels under `dist/release/` with `SHA256SUMS` (see `.github/workflows/release.yml`). Verify checksums before install.