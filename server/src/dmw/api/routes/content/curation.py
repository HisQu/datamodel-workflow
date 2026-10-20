"""Curation of a change set: candidate proposals (possible duplicates of new terms), review
units and per-unit marks (docs/components/curation-ui.md CU-2, CU-5, CU-6).

Reading needs `read_project`. A person's proposal needs `comment`. Resolving or dismissing
one edits the change set, so it needs `propose_change`, as any edit of it does. A mark
needs `review_change` on an item of its unit, or `comment` for units of no item (the
conversation, connected items, checks).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter

from dmw.accounts import Action
from dmw.api.routes.content.change_set_bodies import ChangeSetViewBody
from dmw.api.routes.content.curation_bodies import (
    CandidateListingBody,
    CandidateResolutionBody,
    DismissCandidateBody,
    MarkRequestBody,
    ProposeCandidateBody,
    RenameTermBody,
    ResolveCandidateBody,
    TermCandidateBody,
    UnitsBody,
)
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    ContentCaller,
)
from dmw.api.routes.content.reviews import REVIEW_WRITE_RESPONSES
from dmw.content import (
    CandidateId,
    CandidateScores,
    CandidateSource,
    CandidateSourceKind,
    Evidence,
    EvidenceKind,
    MarkVerdict,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.refs import GitObjectId

curation_router = APIRouter(tags=["curation"])


@curation_router.get(
    "/content/change-sets/{change_set_id}/candidates",
    summary="Possible duplicates of the terms the change set adds, with their evidence",
    responses=CONTENT_READ_RESPONSES,
)
async def list_candidates(change_set_id: str, caller: Caller) -> CandidateListingBody:
    change_set, _ = await _change_set(change_set_id, caller)
    return CandidateListingBody.of(await caller.content.candidates.list_candidates(change_set))


@curation_router.post(
    "/content/change-sets/{change_set_id}/candidates",
    summary="Propose that a term the change set adds may duplicate an existing one",
    responses=REVIEW_WRITE_RESPONSES,
)
async def propose_candidate(
    change_set_id: str, body: ProposeCandidateBody, caller: Caller
) -> TermCandidateBody:
    change_set, project_id = await _change_set(change_set_id, caller)
    await caller.require(Action.COMMENT, project_id)
    actor = caller.principal.user_id
    rationale = body.rationale.strip()
    candidate = await caller.content.candidates.propose(
        change_set,
        head=GitObjectId.parse(body.head),
        term=body.term,
        target=body.target,
        scores=CandidateScores(total=1.0),
        evidence=(Evidence(EvidenceKind.RATIONALE, rationale),) if rationale else (),
        source=CandidateSource(kind=CandidateSourceKind.PERSON, person=actor),
        actor=actor,
    )
    return TermCandidateBody.of(candidate)


@curation_router.post(
    "/content/change-sets/{change_set_id}/candidates/{candidate_id}/resolve",
    summary="Keep the new term, merge it into the existing one, or drop it: one commit",
    responses=REVIEW_WRITE_RESPONSES,
)
async def resolve_candidate(
    change_set_id: str, candidate_id: str, body: ResolveCandidateBody, caller: Caller
) -> CandidateResolutionBody:
    candidate = await _candidate(change_set_id, candidate_id, caller)
    resolved, view = await caller.content.candidates.resolve(
        candidate,
        expected_head=GitObjectId.parse(body.expected_head),
        request=body.to_request(),
        actor=caller.principal.user_id,
    )
    return CandidateResolutionBody.of(resolved, view)


@curation_router.post(
    "/content/change-sets/{change_set_id}/candidates/{candidate_id}/dismiss",
    summary="Dismiss a proposal: the new term is no duplicate of the target",
    responses=CONTENT_WRITE_RESPONSES,
)
async def dismiss_candidate(
    change_set_id: str, candidate_id: str, body: DismissCandidateBody, caller: Caller
) -> TermCandidateBody:
    candidate = await _candidate(change_set_id, candidate_id, caller)
    dismissed = await caller.content.candidates.dismiss(
        candidate, reason=body.reason, actor=caller.principal.user_id
    )
    return TermCandidateBody.of(dismissed)


@curation_router.post(
    "/content/change-sets/{change_set_id}/term-renames",
    summary="Rename a term's IRI in every module and in the change set's own items",
    responses=REVIEW_WRITE_RESPONSES,
)
async def rename_term(
    change_set_id: str, body: RenameTermBody, caller: Caller
) -> ChangeSetViewBody:
    change_set, project_id = await _change_set(change_set_id, caller)
    await caller.require(Action.PROPOSE_CHANGE, project_id)
    view = await caller.content.candidates.rename_term(
        change_set,
        expected_head=GitObjectId.parse(body.expected_head),
        term=body.term,
        new_iri=body.new_iri,
        actor=caller.principal.user_id,
    )
    return ChangeSetViewBody.of(view)


@curation_router.get(
    "/content/change-sets/{change_set_id}/units",
    summary="The change set's review units at its head, and the marks on them",
    responses=CONTENT_READ_RESPONSES,
)
async def list_units(change_set_id: str, caller: Caller) -> UnitsBody:
    change_set, _ = await _change_set(change_set_id, caller)
    return UnitsBody.of(await caller.content.review_marks.units_and_marks(change_set))


@curation_router.put(
    "/content/change-sets/{change_set_id}/marks",
    summary="Mark one review unit OK or needing change at the head, or clear the mark",
    responses=REVIEW_WRITE_RESPONSES,
)
async def mark_unit(change_set_id: str, body: MarkRequestBody, caller: Caller) -> UnitsBody:
    change_set, project_id = await _change_set(change_set_id, caller)
    service = caller.content.review_marks
    _, units = await service.units(change_set)
    unit = next((unit for unit in units if unit.key == body.unit_key), None)
    if unit is not None and unit.items:
        if not await caller.coverage_of(project_id, unit.items):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "You may not mark this unit: you curate none of its items.",
                details={"action": Action.REVIEW_CHANGE.value, "resource_kind": "item"},
            )
    else:
        await caller.require(Action.COMMENT, project_id)
    await service.mark(
        change_set,
        head=GitObjectId.parse(body.head),
        unit_key=body.unit_key,
        verdict=None if body.verdict == "cleared" else MarkVerdict(body.verdict),
        note=body.note,
        actor=caller.principal.user_id,
    )
    return UnitsBody.of(await service.units_and_marks(change_set))


async def _change_set(change_set_id: str, caller: ContentCaller) -> tuple[ChangeSetId, ProjectId]:
    change_set = ChangeSetId.parse(change_set_id)
    _, collection = await caller.content.project_change_sets.project_change_set(change_set)
    await caller.require(Action.READ_PROJECT, collection.project_id)
    return change_set, collection.project_id


async def _candidate(change_set_id: str, candidate_id: str, caller: ContentCaller) -> CandidateId:
    change_set, project_id = await _change_set(change_set_id, caller)
    await caller.require(Action.PROPOSE_CHANGE, project_id)
    candidate = CandidateId.parse(candidate_id)
    if await caller.content.candidates.change_set_of(candidate) != change_set:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The change set has no candidate proposal with this ID.",
            details={"resource_kind": "term_candidate", "candidate_id": candidate_id},
        )
    return candidate
