#!/usr/bin/env python3
"""Read-only Langflow Desktop checks via HTTP and the Desktop venv.

Does not activate, raise, or focus the Desktop application.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DESKTOP_PYTHON = Path.home() / ".langflow" / ".langflow-venv" / "bin" / "python"
TARGET_VERSION = "1.13.5"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-base",
        default="http://127.0.0.1:7860",
        help="Langflow backend base URL (default: loopback Desktop backend).",
    )
    parser.add_argument(
        "--expect-version",
        default=TARGET_VERSION,
        help="Expected Langflow version string from /api/v1/version.",
    )
    args = parser.parse_args(argv)

    errors: list[str] = []
    if not DESKTOP_PYTHON.is_file():
        errors.append(f"Desktop Python missing at {DESKTOP_PYTHON}")
    else:
        print(f"desktop_python={DESKTOP_PYTHON}")

    version_payload = _fetch_json(f"{args.api_base.rstrip('/')}/api/v1/version")
    if version_payload is None:
        errors.append("Could not read /api/v1/version (is the backend running?)")
    else:
        version = str(version_payload.get("version", ""))
        print(f"backend_version={version}")
        if version != args.expect_version:
            errors.append(f"Expected version {args.expect_version!r}, got {version!r}.")

    health_payload = _fetch_json(f"{args.api_base.rstrip('/')}/health")
    if health_payload is None:
        errors.append("Could not read /health")
    else:
        print(f"health={json.dumps(health_payload, sort_keys=True)}")

    if errors:
        for item in errors:
            print(item, file=sys.stderr)
        return 1
    print("desktop_backend_ok")
    return 0


def _fetch_json(url: str) -> dict | None:
    request = urllib.request.Request(url, method="GET")  # nosec B310 — loopback http only
    try:
        with urllib.request.urlopen(request, timeout=5) as response:  # nosec B310
            raw = response.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


if __name__ == "__main__":
    raise SystemExit(main())
