"""A seed's model version, checked as a change set checks it: the content module's own request
builder over the seed's item files, with the DMW library's model checks, which every project
pins, on the configured engine."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.project.check_requests import (
    CHECKED_ITEM_KINDS,
    CheckedItemFile,
    version_checks,
)
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.term_alignment.upstream_modules import UpstreamModules
from dmw.data import build_check_engine
from dmw.kernel.config import load_settings
from dmw.kernel.refs import VersionRef
from dmw.seeding import read_process_seed

if TYPE_CHECKING:
    from dmw.data.checks.engine import EmbeddedCheckEngine
    from dmw.kernel.checks import CheckReport
    from dmw.seeding.process_seed import SeedItem

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
SEED_RUN_SECONDS: Final = 24 * 60 * 60
"""The run budget where a test judges a seed's data: more than any host needs, so a slow
host never reads as a failing check. It never ended a hung run (a started step always
finishes); a test's time bound (tests/time_limits.py) or its job's deadline does. What a spent
budget reports is tested in tests/data/checks/test_check_engine.py, on a controlled clock."""


def held_items(seed: str, *, moved_by: str | tuple[str, ...] | None = None) -> dict[str, SeedItem]:
    """The items of seed folder `seed` by ID; with `moved_by`, targeted seeds' folders, as a
    project holds them once those seeds loaded in that order: their items replace those with
    the same ID, and the items they retire are gone."""
    items = {str(item.file.item_id): item for item in read_process_seed(SEEDS / seed).items}
    for folder in (moved_by,) if isinstance(moved_by, str) else moved_by or ():
        targeted = read_process_seed(SEEDS / folder)
        items |= {str(item.file.item_id): item for item in targeted.items}
        for retired in targeted.retired:
            del items[retired.item_id]
    return items


def checked_items(
    seed: str, *, moved_by: str | tuple[str, ...] | None = None
) -> list[CheckedItemFile]:
    """The item files of seed folder `seed` that its checks read, each by its stored version;
    with `moved_by`, after those targeted seeds loaded (`held_items`)."""
    items = held_items(seed, moved_by=moved_by)
    return [
        CheckedItemFile(
            kind=item.file.content.item_kind,
            item_id=item.file.item_id,
            reference=str(VersionRef.parse(f"{item.file.item_id}@{item.blob}")),
            content=item.content,
        )
        for item in items.values()
        if item.file.content.item_kind in CHECKED_ITEM_KINDS
    ]


def pinned_repositories(
    seed: str, *, moved_by: str | tuple[str, ...] | None = None
) -> dict[str, str]:
    """The repository of each module the seed's upstream pins name, by item ID, as the server
    reads them from the project's pins (`upstream_pins.pinned_repositories`)."""
    return {
        pin.module: str(pin.repository)
        for item in held_items(seed, moved_by=moved_by).values()
        if b'"dmw-upstream-modules/1"' in item.content
        for pin in UpstreamModules.model_validate(json.loads(item.content)["content"]).modules
    }


def seed_check_engine() -> EmbeddedCheckEngine:
    """The engine as DMW ships it, not yet started, with `SEED_RUN_SECONDS` for each run."""
    settings = load_settings(local_configuration_file=None).data.checks
    return build_check_engine(settings.model_copy(update={"maximum_run_seconds": SEED_RUN_SECONDS}))


def model_report(seed: str, *, moved_by: str | tuple[str, ...] | None = None) -> CheckReport:
    """The model checks of seed folder `seed` with the library's, holding what its pins make
    held; with `moved_by`, after those targeted seeds loaded, in that order."""
    library = version_checks(checked_items("library"))
    request = version_checks(
        checked_items(seed, moved_by=moved_by),
        pinned_repositories(seed, moved_by=moved_by),
    ).model_request(library_checks=library.graph_checks(CheckedGraph.MODEL))

    async def run() -> CheckReport:
        engine = seed_check_engine()
        engine.start()
        try:
            return await engine.run_checks(request)
        finally:
            await engine.stop()

    return asyncio.run(run())
