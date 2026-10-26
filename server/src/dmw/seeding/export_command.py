"""`dmw-seed-export`: write merged project items into a seed folder, with their provenance.

    uv run dmw-seed-export --project demo --email ada@example.invalid \
        --items with-dependencies:<workflow item id> --to seed/my-process

The server must be running. The password is asked for, or read from standard input with
`--password-stdin`; it is never taken from an argument or the environment.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.seeding.api_client import DmwApiClient
from dmw.seeding.command import DEFAULT_SERVER_ORIGIN, EXIT_CODE_FAILED, read_password
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.seed_export import PROVENANCE_FILE, ItemSelection, export_items
from dmw.seeding.urllib_transport import UrllibTransport

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.seeding.seed_export import ExportReport


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    try:
        selection = ItemSelection.parse(options.items)
        password = read_password(read_from_stdin=options.password_stdin)
        api = DmwApiClient(UrllibTransport(options.server))
        api.log_in(options.email, password)
        report = export_items(
            api,
            project_name=options.project,
            selection=selection,
            seed_directory=options.to,
            version=options.version,
            with_history=options.with_history,
        )
    except SeedingFailedError as error:
        sys.stderr.write(f"Export stopped: {error.message}\n")
        return EXIT_CODE_FAILED
    sys.stdout.write(_report_text(options.to, report))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dmw-seed-export",
        description="Write merged items of a project (processes authored in DMW, for "
        "example) into a seed folder that dmw-seed-processes loads, byte for byte, with "
        f"where each version came from in {PROVENANCE_FILE}.",
    )
    parser.add_argument("--project", required=True, help="the project's name")
    parser.add_argument("--email", required=True, help="a user who may read the project")
    parser.add_argument(
        "--items",
        required=True,
        help="all, kind:<kind>, id:<item id> or with-dependencies:<item id> (the item and "
        "every item its files name, transitively), joined by commas",
    )
    parser.add_argument("--to", type=Path, required=True, help="the seed folder to write")
    parser.add_argument(
        "--version", help="commit ID of the data model version (default: the latest)"
    )
    parser.add_argument(
        "--with-history",
        action="store_true",
        help="also write every merged change set that brought an earlier version of an "
        "exported item, restricted to the exported items, into history/ (for a library)",
    )
    parser.add_argument(
        "--server",
        default=DEFAULT_SERVER_ORIGIN,
        help=f"the origin of app and API (default {DEFAULT_SERVER_ORIGIN})",
    )
    parser.add_argument(
        "--password-stdin", action="store_true", help="read the password from standard input"
    )
    return parser


def _report_text(seed_directory: Path, report: ExportReport) -> str:
    lines = [
        f"Exported {len(report.items)} items of data model version {report.model_version} "
        f"into {seed_directory}:",
        *(
            f"  {item.path.as_posix()}  {item.entry.reference}  ({item.made_by})"
            for item in report.items
        ),
        f"Provenance: {seed_directory / PROVENANCE_FILE}",
        *(() if report.history is None else (f"History: {seed_directory / report.history}",)),
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
