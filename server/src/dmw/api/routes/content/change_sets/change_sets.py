"""Change sets of a project's content (content spec D-5, D-12, D-13).

Proposing, committing, resubmitting, reopening and running checks need `propose_change`
in the project, and keeping every item as declared (`exact_items`) `manage_project_settings`
too; reading needs `read_project`, as does reading the checks of a model version
outside any change set (FR-MODEL-4), which sits here beside the check bodies. Review
outcomes (approve, request changes, scrap, merge) are the review routes' (`reviews.py`,
docs/components/reviews.md).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query, Response

from dmw.accounts import Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.change_sets.change_set_bodies import (
    ChangeSetBody,
    ChangeSetCommitBody,
    ChangeSetProposalBody,
    ChangeSetViewBody,
    CheckRunBody,
    NothingToChangeBody,
    TransitionBody,
    VersionChecksBody,
)
from dmw.api.routes.content.change_sets.dependent_move_bodies import DependentMovesBody
from dmw.api.routes.content.change_sets.term_alignment_bodies import ChangeSetAlignmentsBody
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.content.public.project import (
    CheckStart,
    NothingToChange,
    ProcessChecks,
    requested_run,
)
from dmw.content.public.reviews import FOLLOW_KEY_PREFIX
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import GitObjectId

DEFAULT_PAGE_SIZE: Final = 50

CHANGE_SET_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_WRITE_RESPONSES,
    409: problem_response_documentation(
        "`content_version_conflict` (the change set moved; read it again) or "
        "`illegal_state_transition`."
    ),
    422: problem_response_documentation(
        "`request_validation_failed`, `rdf_syntax_invalid` or `invalid_value`."
    ),
}

change_sets_router = APIRouter(tags=["change sets"])


@change_sets_router.post(
    "/projects/{project_id}/content/change-sets",
    summary="Propose a change set with item edits; it is checked at once",
    description=(
        "Edits that would store what the latest model version holds open no change set: "
        "the answer is then 200 with `nothing_to_change`."
    ),
    status_code=HTTPStatus.CREATED,
    responses={
        **CHANGE_SET_WRITE_RESPONSES,
        HTTPStatus.OK: {"model": NothingToChangeBody, "description": "Nothing to change."},
    },
)
async def propose_change_set(
    project_id: str, body: ChangeSetProposalBody, caller: Caller, response: Response
) -> ChangeSetViewBody | NothingToChangeBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    await _admit_exact_items(caller, project, exact=body.exact_items)
    await _admit_process_checks(caller, project, body.process_checks)
    proposed = await caller.content.project_change_sets.propose(
        project_id=project,
        title=body.title,
        description=body.description,
        client_key=body.client_key,
        edits=[edit.to_edit() for edit in body.edits],
        actor=caller.principal.user_id,
        admit_pins=caller.pin_admission(project),
        exact_items=body.exact_items,
        process_checks=body.process_checks,
    )
    if isinstance(proposed, NothingToChange):
        response.status_code = HTTPStatus.OK
        return NothingToChangeBody.of(proposed)
    return ChangeSetViewBody.of(proposed)


@change_sets_router.get(
    "/projects/{project_id}/content/change-sets",
    summary="The project's change sets, newest first",
    responses=CONTENT_READ_RESPONSES,
)
async def list_change_sets(
    project_id: str,
    caller: Caller,
    state: ChangeSetState | None = None,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[ChangeSetBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    records = await caller.content.project_change_sets.list_change_sets(
        project, state=state, limit=limit
    )
    return [ChangeSetBody.of(record, project) for record in records]


@change_sets_router.get(
    "/projects/{project_id}/content/upstream-imports",
    summary="The imports of a newer upstream version that wait for review or revision, "
    "newest first",
    description="The open or sent-back change sets proposed under an import's key, so the data "
    "model page leads to them.",
    responses=CONTENT_READ_RESPONSES,
)
async def list_waiting_upstream_imports(project_id: str, caller: Caller) -> list[ChangeSetBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    waiting = await caller.content.project_change_sets.deciding_keyed(project, FOLLOW_KEY_PREFIX)
    return [ChangeSetBody.of(record, project) for record in waiting]


@change_sets_router.get(
    "/content/change-sets/{change_set_id}",
    summary="A change set with its triple-level diff and the checks of its head",
    responses=CONTENT_READ_RESPONSES,
)
async def read_change_set(change_set_id: str, caller: Caller) -> ChangeSetViewBody:
    change_set, _ = await _permitted_change_set(change_set_id, caller, Action.READ_PROJECT)
    return ChangeSetViewBody.of(
        await caller.content.project_change_sets.change_set_view(change_set)
    )


@change_sets_router.get(
    "/content/change-sets/{change_set_id}/term-alignments",
    summary="Each term the change set adds, with its mappings to the bound reference "
    "vocabularies and its trigger evidence",
    responses=CONTENT_READ_RESPONSES,
)
async def read_term_alignments(change_set_id: str, caller: Caller) -> ChangeSetAlignmentsBody:
    change_set, _ = await _permitted_change_set(change_set_id, caller, Action.READ_PROJECT)
    return ChangeSetAlignmentsBody.of(
        await caller.content.term_alignments.change_set_alignments(change_set)
    )


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/commits",
    summary="Commit item edits on the head the caller saw; the new head is checked",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def commit_item_edits(
    change_set_id: str, body: ChangeSetCommitBody, caller: Caller
) -> ChangeSetViewBody:
    change_set, project = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    await _admit_exact_items(caller, project, exact=body.exact_items)
    view = await caller.content.project_change_sets.commit_item_edits(
        change_set,
        expected_head=GitObjectId.parse(body.expected_head),
        edits=[edit.to_edit() for edit in body.edits],
        actor=caller.principal.user_id,
        client_key=body.client_key,
        admit_pins=caller.pin_admission(project),
        exact_items=body.exact_items,
    )
    return ChangeSetViewBody.of(view)


@change_sets_router.get(
    "/content/change-sets/{change_set_id}/dependents",
    summary="The items that still pin an older version of what the change set changes, and the "
    "edits that move them, with the Workflows that run them, for `…/commits` (#282)",
    responses=CONTENT_READ_RESPONSES,
)
async def read_dependents(change_set_id: str, caller: Caller) -> DependentMovesBody:
    change_set, _ = await _permitted_change_set(change_set_id, caller, Action.READ_PROJECT)
    return DependentMovesBody.of(
        await caller.content.project_change_sets.dependent_moves(change_set)
    )


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/checks",
    summary="Run the checks on the change set's head again",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def run_checks(
    change_set_id: str,
    caller: Caller,
    *,
    once: Annotated[
        bool,
        Query(
            description="The review page's own start on an unchecked head: answers with the "
            "head's stored run or the one in progress, and never runs a head twice."
        ),
    ] = False,
) -> CheckRunBody:
    change_set = await caller.require_check_request(change_set_id)
    checks = caller.content.project_change_sets
    start = CheckStart.REVIEW_OPEN if once else CheckStart.REQUESTED
    return CheckRunBody.of(requested_run(await checks.run_checks(change_set, start)))


@change_sets_router.get(
    "/projects/{project_id}/content/ontology/checks",
    summary="The model's checks of a model version: shapes, competency questions and "
    "consistency, as a change set's base is checked",
    responses=CONTENT_READ_RESPONSES,
    tags=["ontology"],
)
async def read_model_version_checks(
    project_id: str,
    caller: Caller,
    version: Annotated[
        str | None, Query(description="Commit ID of the model version; the latest if none.")
    ] = None,
    *,
    again: Annotated[
        bool,
        Query(
            description="Run again the checks that did not finish in time, instead of "
            "showing their kept report (checks.md, reuse of a report)."
        ),
    ] = False,
) -> VersionChecksBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    checks = await caller.content.project_change_sets.model_version_checks(
        model_version, view=not again
    )
    readiness = await caller.content.data_model_readiness.readiness(model_version, checks.model)
    return VersionChecksBody.of(model_version, checks, readiness)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/resubmit",
    summary="Resubmit a change set that was sent back; it is checked again",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def resubmit_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> ChangeSetViewBody:
    change_set, _ = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    view = await caller.content.project_change_sets.resubmit_change_set(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return ChangeSetViewBody.of(view)


@change_sets_router.post(
    "/content/change-sets/{change_set_id}/reopen",
    summary="Reopen a scrapped change set",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def reopen_change_set(
    change_set_id: str, body: TransitionBody, caller: Caller
) -> ChangeSetViewBody:
    change_set, _ = await _permitted_change_set(change_set_id, caller, Action.PROPOSE_CHANGE)
    await caller.content.change_sets.reopen_change_set(
        change_set, actor=caller.principal.user_id, reason=body.reason
    )
    return await _view(change_set, caller)


async def _admit_exact_items(caller: ContentCaller, project: ProjectId, *, exact: bool) -> None:
    """Keeping every item as declared (`exact_items`, workflow-names WN-3f) skips the name rule
    that keeps the project's lists tidy, so a seed's load reproduces its recorded history: those
    who administer the project vouch for that (the design lead's change B, 4 Nov)."""
    if exact:
        await caller.require(Action.MANAGE_PROJECT_SETTINGS, project)


async def _admit_process_checks(
    caller: ContentCaller, project: ProjectId, selection: ProcessChecks
) -> None:
    """A run without its process checks would hide a violation that blocks the merge (reviews.md
    R-3), so only the installation's load of its own library chooses (ADR-0037, amendment 4)."""
    if selection is ProcessChecks.AS_TOUCHED:
        return
    if not await caller.accounts.installation.loads_own_library(caller.session, project):
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "Only the installation's own load of the DMW library chooses its process checks.",
        )


async def _permitted_change_set(
    change_set_id: str, caller: ContentCaller, action: Action
) -> tuple[ChangeSetId, ProjectId]:
    change_set = ChangeSetId.parse(change_set_id)
    _, collection = await caller.content.project_change_sets.project_change_set(change_set)
    await caller.require(action, collection.project_id)
    return change_set, collection.project_id


async def _view(change_set: ChangeSetId, caller: ContentCaller) -> ChangeSetViewBody:
    return ChangeSetViewBody.of(
        await caller.content.project_change_sets.change_set_view(change_set)
    )
