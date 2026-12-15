"""`dmw-usage-counts`: print, as one JSON object, aggregate numbers about named projects on this
installation, for a paper's table of use (docs/deploy.md, "Counting use").

    dmw-usage-counts --project alpha=<project id> --project beta=<project id> [--deadline 600]
        [--item <item id> --item <item id> ...]

With `--item`, it also counts how many of the projects no alias names use those items, per
item ID (`counting.ItemUsers`): numbers and the item IDs given, no project.

It reads the configuration the server reads (`DMW_LOCAL_CONFIGURATION_FILE`), so no credential
passes through its command line or output. It only reads: the database through a read-only
view that refuses every write, and the content repositories only if they are on a read-only
file system; it refuses to start otherwise. It stops itself at the deadline. Standard output
holds the report and nothing else; a failure prints only its category, never a message, a
record or a value.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
import threading
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.api.routes.server_build import BUILD_FILE, deployed_commit
from dmw.kernel.config import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, load_settings
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.json_forms import readable_json_text
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.usage_counts.counting import ALIAS_PATTERN, REPORT_FORMAT, count_usage

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.config import DmwSettings
    from dmw.usage_counts.counting import JsonCounts, UsageReport

DEFAULT_DEADLINE_SECONDS: Final = 600
EXIT_FAILED: Final = 1
EXIT_DEADLINE: Final = 3
WRITABLE_REPOSITORIES: Final = "write_path_reachable"
DEADLINE_EXCEEDED: Final = "deadline_exceeded"

_output_lock = threading.Lock()


def main(arguments: Sequence[str] | None = None) -> int:
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    options = _parser().parse_args(arguments)
    watchdog = threading.Timer(options.deadline, _stop_at_deadline)
    watchdog.daemon = True
    watchdog.start()
    try:
        settings = load_settings(local_configuration_file=_configuration_file())
        if writable_repositories(settings):
            return _fail(WRITABLE_REPOSITORIES)
        items = frozenset(options.item or ())
        report = asyncio.run(_count(settings, dict(options.project), items))
    except DmwError as error:
        return _fail(error.code.identifier)
    except Exception as error:  # noqa: BLE001 - every failure prints its category alone
        return _fail(type(error).__name__)
    finally:
        watchdog.cancel()
    _print(report.as_json(deployed_commit(BUILD_FILE)))
    return 0


def writable_repositories(settings: DmwSettings) -> bool:
    """Whether this process could write the content repositories. On the server's volume
    mounted read-only it cannot, whoever it runs as (the file system refuses)."""
    return os.access(settings.content.repositories_root_directory, os.W_OK)


async def _count(
    settings: DmwSettings, projects: dict[str, ProjectId], items: frozenset[ItemId]
) -> UsageReport:
    async with open_mongo_database_connection(settings.mongo) as connection:
        return await count_usage(settings, connection, projects, items)


def _project(text: str) -> tuple[str, ProjectId]:
    alias, separator, project = text.partition("=")
    if not separator or ALIAS_PATTERN.fullmatch(alias) is None:
        message = "expected ALIAS=PROJECT_ID, the alias a letter then letters, digits, - or _"
        raise argparse.ArgumentTypeError(message)
    try:
        return alias, ProjectId.parse(project)
    except DmwError:
        message = "the project ID is no DMW project ID"
        raise argparse.ArgumentTypeError(message) from None


def _item(text: str) -> ItemId:
    try:
        return ItemId.parse(text)
    except DmwError:
        message = "the item ID is no DMW item ID"
        raise argparse.ArgumentTypeError(message) from None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dmw-usage-counts",
        description="Print aggregate counts about named projects as JSON; reads only.",
    )
    parser.add_argument(
        "--project",
        type=_project,
        action="append",
        required=True,
        help="ALIAS=PROJECT_ID; the output names the project by ALIAS only (repeatable)",
    )
    parser.add_argument(
        "--item",
        type=_item,
        action="append",
        help="ITEM_ID: also count the other projects that use it (repeatable)",
    )
    parser.add_argument(
        "--deadline",
        type=int,
        default=DEFAULT_DEADLINE_SECONDS,
        help="seconds after which the command stops itself",
    )
    return parser


def _configuration_file() -> Path | None:
    configured = os.environ.get(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE)
    return Path(configured) if configured is not None else None


def _fail(category: str) -> int:
    _print({"format": REPORT_FORMAT, "error": {"category": category}})
    return EXIT_FAILED


def _stop_at_deadline() -> None:
    _print({"format": REPORT_FORMAT, "error": {"category": DEADLINE_EXCEEDED}})
    os._exit(EXIT_DEADLINE)


def _print(report: JsonCounts) -> None:
    with _output_lock:
        sys.stdout.write(readable_json_text(report) + "\n")
        sys.stdout.flush()
