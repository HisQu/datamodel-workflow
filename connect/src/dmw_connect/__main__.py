"""Pair this computer and serve provider calls through its outbound connection."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import logging
import sys

from .client import ConnectionOptions, RevokedError, exchange_code, serve, server_origin
from .credentials import forget, load, require_store, save


def main() -> int:
    parser = argparse.ArgumentParser(prog="dmw-connect")
    parser.add_argument("--server", required=True, help="Exact DMW website origin")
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
    args = parser.parse_args()
    try:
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
                    ),
                )
            )
        else:
            forget(origin)
            print("Stored device credential removed from this machine.")
        return 0
    except (ValueError, RuntimeError, RevokedError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
