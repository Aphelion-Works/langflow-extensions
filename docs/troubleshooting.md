# Troubleshooting

## Backend not reachable

Run `python scripts/check_desktop_backend.py`. If `/api/v1/version` fails, start Langflow Desktop or check that port `7860` is free. Diagnostics use HTTP only; the app is not brought to the front.

## Providers missing after install

- Confirm the wheel installed into `~/.langflow/.langflow-venv` (`pip show lfx-custom-providers`).
- Restart Desktop after install; live extensions load on startup.
- Ensure the registry is not empty before `build`; empty manifests are refused.
- Check **pending restart** in the manager diagnostics when the registry hash changed.

## Wrong endpoint or credentials

- Custom providers use per-provider `LF_CUSTOM_<HEX>_BASE_URL` and `LF_CUSTOM_<HEX>_API_KEY` variables. They do not read `OPENAI_API_KEY`.
- For non-loopback hosts set `LANGFLOW_SSRF_ALLOWED_HOSTS` and `LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS` as documented in [custom-providers.md](custom-providers.md).

## Pip install failed

- Verify `~/.langflow/.langflow-venv/bin/python` exists.
- Use `langflow-providers install --desktop --wheel <path> --dry-run` to inspect the command.
- Roll back from `dist/rollback/` or reinstall the previous wheel listed in `SHA256SUMS`.

## Import refused

Import never replaces existing provider ids. Remove duplicates or edit the export before import.

## Still stuck

Capture manager diagnostics, `check_desktop_backend.py` output, and redacted Langflow logs. Do not paste API keys into issues.