"""Spec: `dmw-usage-counts` (dmw.usage_counts) counts, per named project, what each row of the
paper's table of use defines, and writes nothing: the database and the content repositories
are byte for byte the same afterwards. It names projects only by the aliases it is given.
MongoDB and Git; fictional records only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.usage_counts.counting import count_usage
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional
from tests.usage_counts.fictional_installation import (
    ALPHA,
    BETA,
    database_snapshot,
    fictional_installation,
    files_snapshot,
)

if TYPE_CHECKING:
    from pathlib import Path


pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_each_row_counts_what_it_defines_and_nothing_is_written(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        async with open_mongo_database_connection(settings.mongo) as connection:
            await fictional_installation(settings, connection)
            database_before = database_snapshot(settings)
            repositories_before = files_snapshot(settings.content.repositories_root_directory)

            report = await count_usage(settings, connection, {"alpha": ALPHA, "beta": BETA})

            assert database_snapshot(settings) == database_before
            assert (
                files_snapshot(settings.content.repositories_root_directory) == repositories_before
            )
    finally:
        release_test_database(settings)

    assert report.other_projects == 1
    assert set(report.projects) == {"alpha", "beta"}
    assert report.projects["alpha"] == {
        "corpus_documents": 3,  # the archived corpus's two are not the project's corpus
        "corpora": 1,
        "own_items": 5,  # a Workflow, its own step, a prompt, the bindings, a question
        "own_process_definitions": 4,  # all but the competency question
        # Two library steps the Workflow pins (one twice) and the library Workflow the
        # bindings run; the item bound to a role is the project's own.
        "library_items_used": 3,
        "change_sets": {
            "opened": 6,
            "merged": 2,
            "sent_back": 2,  # one sent back and resubmitted, one sent back now
            "scrapped": 1,
            "open_now": 3,
            "with_failing_check": 2,  # a failing process check counts; cannot_run does not
            "opened_by_installation": 1,  # a library update
            "replayed": 1,
        },
        "runs": {"recorded": 3, "completed": 2, "imported": 1},
        "accepted_results": {
            "accepted_results": 3,
            "accepted_instance_data_results": 2,
            "accepted_statements": 3,
            "statements_with_complete_provenance": 2,
            "results_without_resolvable_provenance": 1,
        },
    }
    beta = report.projects["beta"]
    assert beta["own_items"] == 0
    assert set(beta["change_sets"].values()) == {0}  # type: ignore[attr-defined]
    assert fictional.PROJECT not in str(report.as_json(None))
