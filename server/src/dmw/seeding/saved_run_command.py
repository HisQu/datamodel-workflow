"""`dmw-saved-run-export`: save a finished Thread as a saved run file, for a seed's
`saved_runs` folder (saved_runs.py).

    uv run dmw-saved-run-export --thread <thread id> --email ada@example.invalid \
        --to seed/example/saved-runs/02-annotate-and-model.json \
        [--after-change-set <change set id> …]

`--after-change-set` names change sets merged before the run that it needs, such as a
capability override; they are replayed first. The Thread must be saved, not live. The
password is asked for, or read from standard input with `--password-stdin`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding.api_client import DmwApiClient
from dmw.seeding.command import DEFAULT_SERVER_ORIGIN, EXIT_CODE_FAILED, read_password
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.saved_runs import export_saved_run
from dmw.seeding.urllib_transport import UrllibTransport

if TYPE_CHECKING:
    from collections.abc import Sequence


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    try:
        password = read_password(read_from_stdin=options.password_stdin)
        api = DmwApiClient(UrllibTransport(options.server))
        api.log_in(options.email, password)
        run = export_saved_run(
            api, options.thread, after_change_sets=tuple(options.after_change_set or ())
        )
    except SeedingFailedError as error:
        sys.stderr.write(f"Export stopped: {error.message}\n")
        return EXIT_CODE_FAILED
    value = run.model_dump(mode="json")
    options.to.parent.mkdir(parents=True, exist_ok=True)
    options.to.write_bytes(readable_json_bytes(value))
    sys.stdout.write(
        f"Saved {options.thread} to {options.to}: {len(run.change_sets)} change sets, "
        f"documents {', '.join(run.corpus_keys) or 'none'}, recorded with {run.provenance.model}\n"
    )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dmw-saved-run-export",
        description="Save a finished Thread, with the change sets it made, as a saved run file "
        "that a seed imports as an example Thread without running any AI model.",
    )
    parser.add_argument("--thread", required=True, help="the Thread's ID")
    parser.add_argument("--to", type=Path, required=True, help="the saved run file to write")
    parser.add_argument("--email", required=True, help="a user who may read the project")
    parser.add_argument(
        "--server",
        default=DEFAULT_SERVER_ORIGIN,
        help=f"the origin of app and API (default {DEFAULT_SERVER_ORIGIN})",
    )
    parser.add_argument(
        "--after-change-set",
        action="append",
        help="a change set merged before the run that it needs; replayed first (repeatable)",
    )
    parser.add_argument(
        "--password-stdin", action="store_true", help="read the password from standard input"
    )
    return parser


if __name__ == "__main__":
    sys.exit(main())
