"""What `dmw-usage-counts` counts: per named project, the aggregate numbers each module owns
(content's corpus, items and change sets; Threads' Runs; knowledge data's accepted results),
and how many other projects there are; given item IDs, how many of those other projects use
each (`ItemUsers`), to judge a library retirement. Read-only: it is given a read-only
connection, and the modules' counters call only reads."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.accounts import installation_account_id
from dmw.content.public.services import build_project_content_counter
from dmw.data import accepted_result_counts, build_knowledge_data
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.read_only import ReadOnlyDatabaseConnection
from dmw.threads import count_project_runs, workflows_run

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.persistence.ports import DatabaseConnection

REPORT_FORMAT: Final = "dmw-usage-counts/1"
ALIAS_PATTERN: Final = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
"""An alias names a project in the output instead of its title or ID."""

type JsonCounts = dict[str, object]


@dataclass(frozen=True, slots=True)
class ItemUsers:
    """Of the projects no alias names, those that use an item asked about that is not their own
    (so the library holding them is not counted): their own items pin one (lineage left out),
    their bindings run or bind one, or one of their Runs was started from one (`items_used`,
    `workflows_run`). Counts and the item IDs asked about only, no project."""

    projects: int
    """Projects that use at least one of the items."""
    by_item: dict[str, int]
    """Each item ID asked about, and how many of those projects use it."""


@dataclass(frozen=True, slots=True)
class UsageReport:
    projects: dict[str, JsonCounts]
    """Each alias's counts."""
    other_projects: int
    """Projects with project content that no alias names: a count, nothing else."""
    item_users: ItemUsers | None = None
    """`None` when no item was asked about."""

    def as_json(self, commit: str | None) -> JsonCounts:
        report: JsonCounts = {
            "format": REPORT_FORMAT,
            "commit": commit,
            "projects": self.projects,
            "other_projects": self.other_projects,
        }
        if self.item_users is not None:
            report["item_users"] = asdict(self.item_users)
        return report


async def count_usage(
    settings: DmwSettings,
    connection: DatabaseConnection,
    projects: Mapping[str, ProjectId],
    items: frozenset[ItemId] = frozenset(),
) -> UsageReport:
    """The counts of `projects` (alias to project) over `connection`, which this wraps
    read-only before any module sees it, and, given `items`, how many other projects use them.
    An alias's project must have project content."""
    read_only = ReadOnlyDatabaseConnection(connection)
    content = build_project_content_counter(settings.content, read_only)
    knowledge = build_knowledge_data(
        settings.data, read_only, now=lambda: datetime.now(UTC), store_directory=None
    )
    known = await content.project_ids()
    installation = await installation_account_id(read_only)
    if any(project_id not in known for project_id in projects.values()):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND, "An alias names no project with project content."
        )
    counted: dict[str, JsonCounts] = {}
    for alias, project_id in projects.items():
        counted[alias] = {
            **asdict(await content.counts(project_id, installation=installation)),
            "runs": asdict(await count_project_runs(read_only, project_id)),
            "accepted_results": asdict(await accepted_result_counts(knowledge, project_id)),
        }
    others = known - frozenset(projects.values())
    item_users = None
    if items:
        wanted = frozenset(str(item) for item in items)
        by_item = dict.fromkeys(sorted(wanted), 0)
        users = 0
        for project_id in others:
            run = frozenset(str(item) for item in await workflows_run(read_only, project_id, items))
            used = await content.items_used(project_id, run=run) & wanted
            users += bool(used)
            for item in used:
                by_item[item] += 1
        item_users = ItemUsers(projects=users, by_item=by_item)
    return UsageReport(counted, len(others), item_users)
