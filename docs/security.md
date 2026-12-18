# Security notes

- Registry JSON and exports must not contain API keys, tokens, or passwords. Imports reject secret field names.
- The provider manager binds to loopback only; mutating requests require a CSRF token.
- HTTP clients use Langflow SSRF-safe helpers; do not disable SSRF checks.
- Release artifacts are built in CI without real credentials. Example endpoints use fictional `127.0.0.1` ports.
- Gitleaks scans full git history in CI; keep test fixtures low-entropy (`aaaaaaaaaa` style), not realistic API keys.
- Do not publish wheels to public indexes without explicit approval.