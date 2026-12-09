"""What `dmw-usage-counts` counts: per named project, the aggregate numbers each module owns
(content's corpus, items and change sets; Threads' Runs; knowledge data's accepted results),
and how many other projects there are. Read-only: it is given a read-only connection, and the
modules' counters call only reads."""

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
from dmw.threads import count_project_runs

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.ports import DatabaseConnection

REPORT_FORMAT: Final = "dmw-usage-counts/1"
ALIAS_PATTERN: Final = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
"""An alias names a project in the output instead of its title or ID."""

type JsonCounts = dict[str, object]


@dataclass(frozen=True, slots=True)
class UsageReport:
    projects: dict[str, JsonCounts]
    """Each alias's counts."""
    other_projects: int
    """Projects with project content that no alias names: a count, nothing else."""

    def as_json(self, commit: str | None) -> JsonCounts:
        return {
            "format": REPORT_FORMAT,
            "commit": commit,
            "projects": self.projects,
            "other_projects": self.other_projects,
        }


async def count_usage(
    settings: DmwSettings, connection: DatabaseConnection, projects: Mapping[str, ProjectId]
) -> UsageReport:
    """The counts of `projects` (alias to project) over `connection`, which this wraps
    read-only before any module sees it. An alias's project must have project content."""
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
    return UsageReport(projects=counted, other_projects=len(known - frozenset(projects.values())))
