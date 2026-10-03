"""Pair, configure and run the personal outbound connection."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import logging
import sys
from dataclasses import asdict
from functools import partial
from pathlib import Path
from typing import Any

from .client import ConnectionOptions, RevokedError, await_confirmation, exchange_code, serve, server_origin
from .config import LocalConfiguration, default_config_path, load_configuration, save_configuration
from .credentials import forget, load, require_store, save
from .lifecycle import RunnerLease, StartupPlan, disable_startup, enable_startup, startup_status
from .providers import DEFAULT_PROBE_TIMEOUT_SECONDS, bounded_probe, probe_observations
from .setup import sign_in
from .updates import update_from_package
from .guidance import Component, failure_guidance, provider_guidance, sign_in_guidance, update_guidance

_PROFILE_ARGUMENTS = (
    ("--codex-home", "codex_home", "Dedicated provider-owned Codex profile directory"),
    ("--codex-executable", "codex_native_executable", "Native Codex executable verified by GTA"),
    ("--gemini-home", "gemini_home", "Dedicated provider-owned Gemini CLI home directory"),
    ("--gemini-bundle", "gemini_cli_bundle", "Official Gemini CLI bundle/gemini.js verified by GTA"),
    ("--gemini-node", "gemini_node_executable", "Node executable verified by GTA"),
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dmw-connect")
    parser.add_argument("--server", help="Exact DMW website origin")
    parser.add_argument("--config", type=Path, help="Local non-secret Connect configuration")
    subcommands = parser.add_subparsers(dest="command", required=True)
    pair = subcommands.add_parser("pair", help="Pair using a code entered privately")
    pair.add_argument("--label", required=True, help="Name shown in website device list")
    run = subcommands.add_parser("run", help="Keep the outbound connection alive")
    configure = subcommands.add_parser("configure", help="Save local settings without pairing or sign-in")
    for command in (run, configure):
        command.add_argument("--max-frame-bytes", type=int, help="Maximum accepted completion frame size")
    subcommands.add_parser("forget", help="Remove this machine's stored device credential")
    status = subcommands.add_parser("status", help="Recheck local provider observations without pairing")
    status.add_argument("--probe-timeout-seconds", type=float, default=DEFAULT_PROBE_TIMEOUT_SECONDS,
                        help="Local recheck deadline; bounded SDK cleanup may follow")
    signin = subcommands.add_parser("sign-in", help="Explicit provider-owned interactive sign-in; recheck separately")
    signin.add_argument("provider", help="Local provider identifier understood by GTA")
    for command in (run, status, configure, signin):
        for flag, name, help_text in _PROFILE_ARGUMENTS:
            command.add_argument(flag, dest=name, type=Path, help=help_text)
    startup = subcommands.add_parser("startup", help="Manage this user's installed Connect login registration")
    startup.add_argument("action", choices=("enable", "disable", "status"))
    update = subcommands.add_parser("update", help="Verify an explicitly selected signed MSI and hand off to Windows Installer")
    update.add_argument("--package", type=Path, required=True)
    update.add_argument("--sha256", required=True)
    update.add_argument("--version", required=True)
    return parser


def _connection(args: argparse.Namespace) -> tuple[str | None, ConnectionOptions]:
    profiles: dict[str, Any] = {name: getattr(args, name, None) for _, name, _ in _PROFILE_ARGUMENTS}
    frame_bytes = getattr(args, "max_frame_bytes", None)
    if args.config is not None and args.command != "configure":
        if any(path is not None for path in profiles.values()) or frame_bytes is not None:
            raise ValueError("Use configuration or direct connection options, not both")
        config = load_configuration(args.config)
        if args.server is not None and server_origin(args.server) != config.server:
            raise ValueError("The selected server differs from the configuration")
        return config.server, config.connection
    options = ConnectionOptions(**profiles, **({"maximum_frame_bytes": frame_bytes} if frame_bytes is not None else {}))
    return args.server, options


def _startup(args: argparse.Namespace) -> None:
    executable = Path(sys.executable).resolve()
    if args.action == "disable":
        disable_startup(executable)
        print("Connect start at login disabled; running work and provider profiles are unchanged.")
        return
    config_path = (args.config or default_config_path()).resolve()
    load_configuration(config_path)
    plan = StartupPlan(executable, config_path)
    if args.action == "enable":
        enable_startup(plan)
    print(json.dumps({"startup": startup_status(plan)}))


def _run(origin: str, options: ConnectionOptions) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    identity = load(origin)
    if identity is None:
        raise ValueError("No paired device for this server; run pair first")
    with RunnerLease():
        asyncio.run(serve(origin, identity, options=options))


def main() -> int:
    parser = _parser()
    args = parser.parse_args()
    if args.command not in {"status", "startup", "sign-in", "update"} and not args.server and args.config is None:
        parser.error("--server or --config is required for pair, run, configure and forget")
    try:
        if args.command == "startup":
            _startup(args)
            return 0
        if args.command == "update":
            result_update = update_from_package(args.package, args.sha256, args.version)
            print(json.dumps({**asdict(result_update), "guidance": asdict(update_guidance(result_update))}))
            return 0 if result_update.state in {"handoff_completed", "restart_required"} else 1
        selected_server, options = _connection(args)
        if args.command == "sign-in":
            result = sign_in(args.provider, options)
            print(json.dumps({**asdict(result), "guidance": asdict(sign_in_guidance(result))}))
            return 1 if result.state == "blocked" or result.exit_code not in (None, 0) else 0
        if args.command == "status":
            observations = asyncio.run(bounded_probe(
                partial(probe_observations, **options.provider_options()),
                timeout_seconds=args.probe_timeout_seconds,
            ))
            print(json.dumps({"reported_providers": observations,
                              "guidance": [asdict(provider_guidance(item)) for item in observations]}, allow_nan=False))
            return 0
        if selected_server is None:
            raise ValueError("An explicit server is required")
        origin = server_origin(selected_server)
        if args.command == "configure":
            save_configuration(args.config or default_config_path(), LocalConfiguration(origin, options))
            print("Connect configuration saved. Pairing and provider sign-in are separate actions.")
            return 0
        require_store()
        if args.command == "pair":
            code = getpass.getpass("Pairing code from the website: ")
            pending = asyncio.run(exchange_code(origin, code, args.label))
            print(f"Pairing pending owner confirmation for device {pending.device_id}.")
            print(f"Confirm this device on the authenticated website with challenge: {pending.confirmation_challenge}")
            identity = asyncio.run(await_confirmation(origin, pending))
            save(origin, identity)
            print("Paired. Run 'dmw-connect --server <origin> run' to connect.")
        elif args.command == "run":
            _run(origin, options)
        else:
            forget(origin)
            print("Stored device credential removed from this machine.")
        return 0
    except (ValueError, RuntimeError, RevokedError, TimeoutError, OSError):
        message = "Provider status unavailable; retry the recheck." if args.command == "status" else "Connect action did not complete; follow the recovery guidance."
        print(message, file=sys.stderr)
        component: Component = "pairing" if args.command == "pair" else "provider" if args.command in {"status", "sign-in"} else "connect"
        print(json.dumps({"guidance": asdict(failure_guidance(component, args.command))}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
