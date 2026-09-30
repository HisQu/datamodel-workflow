"""Pair this computer and serve provider calls through its outbound connection."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import logging
import sys
from functools import partial
from pathlib import Path

from .client import ConnectionOptions, RevokedError, exchange_code, serve, server_origin
from .credentials import forget, load, require_store, save
from .providers import DEFAULT_PROBE_TIMEOUT_SECONDS, bounded_probe, probe_observations


def main() -> int:
    parser = argparse.ArgumentParser(prog="dmw-connect")
    parser.add_argument("--server", help="Exact DMW website origin")
    subcommands = parser.add_subparsers(dest="command", required=True)
    pair = subcommands.add_parser("pair", help="Pair using a code entered privately")
    pair.add_argument(
        "--label", required=True, help="Name shown in website device list"
    )
    run = subcommands.add_parser("run", help="Keep the outbound connection alive")
    run.add_argument(
        "--max-frame-bytes",
        type=int,
        default=1_000_000,
        help="Maximum accepted completion frame size",
    )
    subcommands.add_parser(
        "forget", help="Remove this machine's stored device credential"
    )
    status = subcommands.add_parser("status", help="Recheck local provider observations without pairing")
    status.add_argument("--probe-timeout-seconds", type=float, default=DEFAULT_PROBE_TIMEOUT_SECONDS,
                        help="Local recheck deadline; bounded SDK cleanup may follow")
    for command in (run, status):
        command.add_argument("--codex-home", type=Path,
                             help="Dedicated provider-owned Codex profile directory")
        command.add_argument("--codex-executable", type=Path,
                             help="Native Codex executable verified by GTA")
        command.add_argument("--gemini-home", type=Path,
                             help="Dedicated provider-owned Gemini CLI home directory")
        command.add_argument("--gemini-bundle", type=Path,
                             help="Official Gemini CLI bundle/gemini.js verified by GTA")
        command.add_argument("--gemini-node", type=Path,
                             help="Node executable verified by GTA")
    args = parser.parse_args()
    if args.command != "status" and not args.server:
        parser.error("--server is required for pair, run and forget")
    try:
        if args.command == "status":
            observations = asyncio.run(bounded_probe(partial(
                probe_observations,
                codex_home=args.codex_home,
                codex_native_executable=args.codex_executable,
                gemini_home=args.gemini_home,
                gemini_cli_bundle=args.gemini_bundle,
                gemini_node_executable=args.gemini_node,
            ), timeout_seconds=args.probe_timeout_seconds))
            print(json.dumps({"reported_providers": observations}, allow_nan=False))
            return 0
        origin = server_origin(args.server)
        require_store()
        if args.command == "pair":
            code = getpass.getpass("Pairing code from the website: ")
            paired_identity = asyncio.run(exchange_code(origin, code, args.label))
            save(origin, paired_identity)
            print("Paired. Run 'dmw-connect --server <origin> run' to connect.")
        elif args.command == "run":
            logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
            stored_identity = load(origin)
            if stored_identity is None:
                raise ValueError("No paired device for this server; run pair first")
            asyncio.run(
                serve(
                    origin,
                    stored_identity,
                    options=ConnectionOptions(
                        maximum_frame_bytes=args.max_frame_bytes,
                        codex_home=args.codex_home,
                        codex_native_executable=args.codex_executable,
                        gemini_home=args.gemini_home,
                        gemini_cli_bundle=args.gemini_bundle,
                        gemini_node_executable=args.gemini_node,
                    ),
                )
            )
        else:
            forget(origin)
            print("Stored device credential removed from this machine.")
        return 0
    except (ValueError, RuntimeError, RevokedError, TimeoutError) as error:
        message = "Provider status unavailable; retry the recheck." if args.command == "status" else str(error)
        print(message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
