"""Command line for the custom provider registry.

Scriptable interface for the registry plus a loopback visual manager.
"""

from __future__ import annotations

import argparse
import json
import subprocess  # nosec B404
import sys
from pathlib import Path

from lfx_custom_providers.packaging import (
    build_wheel,
    desktop_python,
    install_command,
)
from lfx_custom_providers.registry import Registry, RegistryError


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except RegistryError as exc:
        print(str(exc), file=sys.stderr)
        return exc.code


def default_config_path() -> Path:
    return Path.home() / ".langflow" / "custom-providers" / "registry.json"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="langflow-providers",
        description="Register OpenAI-compatible Langflow providers without storing API keys.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help="Registry JSON path. Default: ~/.langflow/custom-providers/registry.json",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="Create a provider with a new stable id.")
    add.add_argument("--name", required=True, help="Mutable display name.")
    add.add_argument("--base-url", default=None, help="Optional non-secret API root.")
    add.add_argument(
        "--auth-header",
        dest="auth_header_name",
        default=None,
        metavar="NAME",
        help=(
            "HTTP header for the credential (default Authorization as Bearer). "
            "The secret is never stored in the registry; set the provider's "
            "api_key_variable in Langflow credentials or the matching environment "
            "variable."
        ),
    )
    add.add_argument(
        "--protocol",
        choices=["openai_compatible", "claude_compatible"],
        default=None,
        help=(
            "Chat wire protocol. OpenAI-compatible uses /v1/chat/completions; "
            "Claude-compatible uses /v1/messages."
        ),
    )
    add.set_defaults(func=_add)

    listing = commands.add_parser("list", help="Show registered providers.")
    listing.set_defaults(func=_list)

    rename = commands.add_parser("rename", help="Change a display name only.")
    rename.add_argument("provider_id")
    rename.add_argument("--name", required=True)
    rename.set_defaults(func=_rename)

    remove = commands.add_parser(
        "remove",
        help="Remove a provider definition. Does not delete Langflow credentials.",
    )
    remove.add_argument("provider_id")
    remove.add_argument(
        "--yes",
        action="store_true",
        help="Confirm removal. Without this flag the registry is not changed.",
    )
    remove.set_defaults(func=_remove)

    export = commands.add_parser("export", help="Write a non-secret provider file.")
    export.add_argument("path", type=Path)
    export.add_argument(
        "--include-endpoints",
        action="store_true",
        help="Include base URLs. They can identify private infrastructure.",
    )
    export.set_defaults(func=_export)

    import_cmd = commands.add_parser(
        "import",
        help="Add providers from a file. Existing ids are refused, not replaced.",
    )
    import_cmd.add_argument("path", type=Path)
    import_cmd.set_defaults(func=_import)

    build = commands.add_parser("build", help="Generate a manifest and wheel.")
    build.add_argument(
        "--outdir",
        type=Path,
        default=None,
        help="Wheel directory. Default: <package>/dist",
    )
    build.add_argument(
        "--source",
        type=Path,
        default=None,
        help=argparse.SUPPRESS,
    )
    build.set_defaults(func=_build)

    install = commands.add_parser(
        "install",
        help="Install a built wheel into the Desktop venv. Does not quit Langflow.",
    )
    install.add_argument("--desktop", action="store_true", required=True)
    install.add_argument("--wheel", type=Path, required=True)
    install.add_argument("--dry-run", action="store_true")
    install.set_defaults(func=_install)

    manager = commands.add_parser(
        "serve",
        help="Start the loopback-only provider manager web UI.",
    )
    manager.add_argument("--host", default="127.0.0.1")
    manager.add_argument("--port", type=int, default=8765)
    manager.set_defaults(func=_serve)
    return parser


def _add(args: argparse.Namespace) -> int:
    registry = Registry.load(args.config)
    provider = registry.add(
        args.name,
        base_url=args.base_url,
        auth_header_name=args.auth_header_name,
        protocol=args.protocol,
    )
    registry.save()
    print(provider.id)
    return 0


def _list(args: argparse.Namespace) -> int:
    registry = Registry.load(args.config)
    if not registry.providers:
        print("No custom providers.")
        return 0
    for item in registry.providers:
        endpoint = item.base_url or "(no base URL stored)"
        print(
            f"{item.id}\t{item.canonical_name}\t{item.display_name}\t"
            f"{item.protocol}\t{endpoint}"
        )
    return 0


def _rename(args: argparse.Namespace) -> int:
    registry = Registry.load(args.config)
    provider = registry.rename(args.provider_id, args.name)
    registry.save()
    print(
        f"{provider.id} display name is now {provider.display_name!r}. "
        f"Canonical name {provider.canonical_name!r} and variable keys are unchanged."
    )
    return 0


def _remove(args: argparse.Namespace) -> int:
    registry = Registry.load(args.config)
    provider = registry.get(args.provider_id)
    if not args.yes:
        print(
            f"Refusing to remove {provider.id} ({provider.display_name}). "
            "Saved flows that use this provider may stop working. "
            "Langflow credentials are not deleted. Pass --yes to remove the definition.",
            file=sys.stderr,
        )
        return 2
    registry.remove(provider.id)
    registry.save()
    print(
        f"Removed {provider.id}. Langflow variables "
        f"{provider.base_url_variable} and {provider.api_key_variable} were left in place."
    )
    return 0


def _export(args: argparse.Namespace) -> int:
    registry = Registry.load(args.config)
    document = registry.export_document(include_endpoints=args.include_endpoints)
    args.path.parent.mkdir(parents=True, exist_ok=True)
    args.path.write_text(
        json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Wrote {args.path}")
    return 0


def _import(args: argparse.Namespace) -> int:
    try:
        document = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"Could not read import file: {exc}") from exc
    registry = Registry.load(args.config)
    added = registry.import_document(document)
    registry.save()
    print(f"Imported {len(added)} provider(s).")
    return 0


def _build(args: argparse.Namespace) -> int:
    registry = Registry.load(args.config)
    outdir = args.outdir
    if outdir is None:
        from lfx_custom_providers.packaging import package_root

        outdir = package_root() / "dist"
    wheel = build_wheel(registry, source_root=args.source, outdir=outdir)
    print(wheel)
    return 0


def _install(args: argparse.Namespace) -> int:
    python = desktop_python()
    if not args.dry_run and not python.is_file():
        raise RegistryError(f"Desktop Python was not found at {python}.")
    if not args.wheel.is_file():
        raise RegistryError(f"Wheel was not found at {args.wheel}.")
    command = install_command(python, args.wheel)
    if args.dry_run:
        print(" ".join(command))
        print("Dry run: Langflow was not changed and was not quit.")
        return 0
    completed = subprocess.run(command, check=False)  # nosec B603
    if completed.returncode != 0:
        return completed.returncode
    print(
        "Installed. Restart Langflow Desktop to load the providers. "
        "This command does not quit the app. "
        "The previous wheel, if any, is in the build output rollback directory."
    )
    return 0


def _serve(args: argparse.Namespace) -> int:
    from lfx_custom_providers.manager_web import serve

    if args.host not in {"127.0.0.1", "::1"}:
        raise RegistryError("The manager may bind only to loopback addresses.")
    serve(host=args.host, port=args.port, config=args.config)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
