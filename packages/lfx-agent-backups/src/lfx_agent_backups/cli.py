"""CLI for agent backup export and restore."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from langflow_sdk import Client

from lfx_agent_backups.errors import BackupError
from lfx_agent_backups.export import export_flows, write_provider_registry
from lfx_agent_backups.git_sync import sync_repository
from lfx_agent_backups.restore import restore_flows

DEFAULT_REGISTRY = Path.home() / ".langflow" / "custom-providers" / "registry.json"


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BackupError as exc:
        print(str(exc), file=sys.stderr)
        return exc.code


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="langflow-agent-backup",
        description="Export Langflow flows to Git without credentials or chat history.",
    )
    parser.add_argument(
        "--api-url",
        default=os.environ.get("LANGFLOW_API_URL", "http://127.0.0.1:7860"),
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("LANGFLOW_API_KEY"),
        help="API key header value. Prefer LANGFLOW_API_KEY in the environment.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    export = commands.add_parser("export", help="Write flows to a directory.")
    export.add_argument("--dest", type=Path, required=True)
    export.add_argument("--project", default=None)
    export.add_argument("--providers", type=Path, default=None)
    export.set_defaults(func=_export)

    sync = commands.add_parser(
        "sync", help="Export, then git commit (and optional push)."
    )
    sync.add_argument("--repo", type=Path, required=True)
    sync.add_argument("--flows-dir", type=Path, default=Path("flows"))
    sync.add_argument("--providers", type=Path, default=DEFAULT_REGISTRY)
    sync.add_argument("--project", default=None)
    sync.add_argument("--push", action="store_true")
    sync.add_argument("--remote", default="origin")
    sync.add_argument("--branch", default=None)
    sync.set_defaults(func=_sync)

    restore = commands.add_parser("restore", help="Upsert flows from JSON files.")
    restore.add_argument("--source", type=Path, required=True)
    restore.add_argument("--dry-run", action="store_true")
    restore.set_defaults(func=_restore)

    doctor = commands.add_parser("doctor", help="Check API reachability.")
    doctor.set_defaults(func=_doctor)
    return parser


def _client(args: argparse.Namespace) -> Client:
    if not args.api_key:
        raise BackupError(
            "Set LANGFLOW_API_KEY or pass --api-key. "
            "The backup tool uses the HTTP API only; it does not open the Desktop UI."
        )
    return Client(base_url=args.api_url, api_key=args.api_key)


def _export(args: argparse.Namespace) -> int:
    client = _client(args)
    results = export_flows(client, dest=args.dest, project=args.project)
    if args.providers:
        write_provider_registry(
            source=args.providers, dest=args.dest / "providers" / "registry.json"
        )
    for item in results:
        print(f"{item.status}\t{item.flow_id}\t{item.name}\t{item.path}")
    return 0


def _sync(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    flows_dir = (repo / args.flows_dir).resolve()
    client = _client(args)
    export_flows(client, dest=flows_dir, project=args.project)
    provider_dest = repo / "providers" / "registry.json"
    write_provider_registry(source=args.providers, dest=provider_dest)
    stamp = datetime.now(UTC).replace(microsecond=0).isoformat()
    result = sync_repository(
        repo,
        paths=[flows_dir, provider_dest],
        message=f"backup: langflow export {stamp}",
        push=args.push,
        remote=args.remote,
        branch=args.branch,
    )
    print(result.message)
    return 0


def _restore(args: argparse.Namespace) -> int:
    client = _client(args)
    results = restore_flows(client, source=args.source, dry_run=args.dry_run)
    for item in results:
        print(f"{item.status}\t{item.flow_id}\t{item.path}")
    return 0


def _doctor(args: argparse.Namespace) -> int:
    import json
    import urllib.error
    import urllib.request

    url = f"{args.api_url.rstrip('/')}/api/v1/version"
    request = urllib.request.Request(url, method="GET")  # nosec B310
    try:
        with urllib.request.urlopen(request, timeout=5) as response:  # nosec B310
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise BackupError(f"Backend not reachable: {exc}") from exc
    print(json.dumps(payload, sort_keys=True))
    if not args.api_key:
        print(
            "LANGFLOW_API_KEY is not set; export and restore require it.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
