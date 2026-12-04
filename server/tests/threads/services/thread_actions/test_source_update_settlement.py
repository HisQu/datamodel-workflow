"""Which missing thing settles a source update, and which only makes it wait (M3-1).

A wait that can still end well must never fail or withdraw a request: the sweep tries it
again. Database-free; the errors are the ones the lookups raise.
"""

from __future__ import annotations

import pytest

from dmw.content.public.git_host import UpdateFailure
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.services.thread_actions.source_updates import Settled, settled_by


def _missing(kind: str, *, starting: bool = False) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "Fictional lookup.",
        details={"resource_kind": kind, "starting": True} if starting else {"resource_kind": kind},
    )


def test_a_started_requests_removed_run_withdraws_it() -> None:
    assert settled_by(_missing("thread"), started=True) == Settled("thread", None)


@pytest.mark.parametrize(
    ("error", "started"),
    [
        # The Thread record exists, its first entry not yet: the start is still going on.
        (_missing("thread", starting=True), True),
        # A pending request names no Run of its own yet.
        (_missing("thread"), False),
        # Something the update is not bound to: tried again, never failed blindly.
        (_missing("project_content"), False),
        (_missing("collection_version"), True),
        (DmwError(ErrorCode.RESOURCE_NOT_FOUND, "Fictional lookup."), False),
        (
            DmwError(ErrorCode.INVALID_VALUE, "Fictional.", details={"resource_kind": "corpus"}),
            False,
        ),
    ],
)
def test_a_wait_that_can_still_end_well_settles_nothing(error: DmwError, *, started: bool) -> None:
    assert settled_by(error, started=started) is None


@pytest.mark.parametrize(
    ("kind", "failure"),
    [
        ("workflow", UpdateFailure.WORKFLOW_UNAVAILABLE),
        ("item_version", UpdateFailure.WORKFLOW_UNAVAILABLE),
        # The version exists, but the project's library pins no longer allow it.
        ("version_reference", UpdateFailure.WORKFLOW_UNAVAILABLE),
        ("corpus", UpdateFailure.CORPUS_MISSING),
        ("source_version", UpdateFailure.SOURCE_COMMIT_MISSING),
    ],
)
@pytest.mark.parametrize("started", [False, True])
def test_a_gone_binding_fails_the_request_with_its_reason(
    kind: str, failure: UpdateFailure, *, started: bool
) -> None:
    assert settled_by(_missing(kind), started=started) == Settled(kind, failure)


@pytest.mark.parametrize("code", [ErrorCode.ITEM_RETIRED, ErrorCode.ITEM_WITHDRAWN])
def test_a_workflow_that_may_start_no_new_work_fails_the_request(code: ErrorCode) -> None:
    refused = DmwError(code, "Fictional refusal.")
    assert settled_by(refused, started=False) == Settled(
        "process_item", UpdateFailure.WORKFLOW_UNAVAILABLE
    )
