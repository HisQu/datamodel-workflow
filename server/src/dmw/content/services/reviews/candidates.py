"""Candidate proposals of a change set: propose, list, resolve, dismiss (curation-ui.md
CU-6). Who may do what is module A's answer, asked by the API.

A resolution is one commit, made by `term_resolution_edits` on exactly the head the
curator saw. The commit is recorded with the proposal before the checks run on the new
head, so the matcher there finds the proposal resolved, not gone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, NoReturn, final

from dmw.content.candidates.comparison import compare_fields
from dmw.content.candidates.model import (
    CandidateEvent,
    CandidateState,
    FieldAction,
    Resolution,
)
from dmw.content.candidates.resolution import (
    FieldDefaults,
    RdfItemState,
    ResolutionInputs,
    TextItemState,
    require_compatible,
    term_rename_edits,
    term_resolution_edits,
)
from dmw.content.domain.change_sets import STATES_THAT_TAKE_COMMITS
from dmw.content.process.label_lists import LabelListContent
from dmw.content.project.item_contents import (
    CompetencyQuestionContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.content.services.context import in_worker_thread
from dmw.content.services.reviews.candidate_matching import merged_proposal, new_proposal
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.candidates.comparison import FieldComparison
    from dmw.content.candidates.model import (
        CandidateId,
        CandidateScores,
        CandidateSource,
        Evidence,
        ResolutionRequest,
        TermCandidate,
    )
    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.services.change_sets.change_set_heads import ComparedVersions
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.ids import ChangeSetId, ItemId, UserId
    from dmw.kernel.refs import GitObjectId


_ABSOLUTE_IRI: Final = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|\\^`]+$")
"""As label lists' `AbsoluteIri`: a scheme, then no spaces or IRI delimiters."""


@dataclass(frozen=True, slots=True)
class TermSummary:
    iri: str
    kind: str
    label: str | None
    module: ItemId
    module_name: str


@dataclass(frozen=True, slots=True)
class CandidateView:
    candidate: TermCandidate
    term: TermSummary | None
    target: TermSummary | None
    """`None` where the term or target is gone at the head."""
    fields: tuple[FieldComparison, ...]
    """For open proposals: the side-by-side view and the field choices' defaults."""
    needs_resolution: bool
    """Open, at or above the review threshold: an open finding at merge (R-3)."""
    suggests_merge: bool


@dataclass(frozen=True, slots=True)
class ModuleSummary:
    item_id: ItemId
    name: str


@dataclass(frozen=True, slots=True)
class CandidateListing:
    head: GitObjectId
    candidates: tuple[CandidateView, ...]
    modules: tuple[ModuleSummary, ...]
    """Ontology modules at the head: where a kept new term may go."""
    bulk_keep_threshold: float
    """Open proposals scored below it may be kept in bulk (CU-9)."""


@final
class CandidateService:
    __slots__ = ("_context", "_ontology", "_project_change_sets")

    def __init__(
        self,
        context: ContentContext,
        *,
        ontology: OntologyService,
        project_change_sets: ProjectChangeSetService,
    ) -> None:
        self._context = context
        self._ontology = ontology
        self._project_change_sets = project_change_sets

    async def change_set_of(self, candidate_id: CandidateId) -> ChangeSetId:
        return (await self._candidate(candidate_id)).change_set_id

    async def propose(  # noqa: PLR0913 - one proposal, by keyword
        self,
        change_set_id: ChangeSetId,
        *,
        head: GitObjectId,
        term: str,
        target: str,
        scores: CandidateScores,
        evidence: Sequence[Evidence],
        source: CandidateSource,
        actor: UserId,
    ) -> TermCandidate:
        """A tool's, agent's or person's proposal; merged into one for the same pair."""
        await self._require_deciding(change_set_id)
        versions = await self._project_change_sets.compared_versions(change_set_id)
        if versions.head != head:
            raise DmwError(
                ErrorCode.REVIEW_DECISION_STALE,
                "The change set has another head than the one named; read it again.",
                details={"change_set_id": str(change_set_id), "current_head": str(versions.head)},
            )
        base_model, head_model = await self._models(versions)
        new_term = head_model.terms.get(term)
        existing = base_model.terms.get(target)
        if new_term is None or term in base_model.terms:
            _refuse("term", "The term is not one the change set adds at this head.")
        if existing is None or target not in head_model.terms:
            _refuse(
                "target", "The target is not a term of the data model the change set is based on."
            )
        require_compatible(new_term, existing)
        records = self._context.records.term_candidates
        stored = next(
            (
                c
                for c in await records.list_for(change_set_id)
                if (c.term, c.target) == (term, target)
            ),
            None,
        )
        if stored is None:
            candidate = new_proposal(
                change_set_id=change_set_id,
                head=head,
                term=term,
                target=target,
                scores=scores,
                evidence=evidence,
                source=source,
                actor=actor,
                at=self._context.now(),
            )
            await records.insert(candidate)
            return candidate
        merged = merged_proposal(stored, scores=scores, evidence=evidence, source=source)
        if merged is None:
            return stored
        await records.replace(merged)
        return merged

    async def list_candidates(self, change_set_id: ChangeSetId) -> CandidateListing:
        versions = await self._project_change_sets.compared_versions(change_set_id)
        _, head_model = await self._models(versions)
        settings = self._context.candidates
        defaults = self._field_defaults()
        modules = {module.reference.item_id: module.name for module in head_model.modules}
        earlier: dict[GitObjectId, ModelGraph] = {}
        views = []
        for candidate in await self._context.records.term_candidates.list_for(change_set_id):
            is_open = candidate.state is CandidateState.OPEN
            named_in = head_model
            if candidate.term not in head_model.terms:
                # A term a merge or drop removed is named as it was where it was resolved
                # (#242), or where it was found.
                resolution = candidate.resolution
                at = candidate.found_at_head if resolution is None else resolution.resolved_head
                if at not in earlier:
                    version = CollectionVersionRef(versions.collection_id, at)
                    earlier[at] = await self._ontology.model_graph(version)
                named_in = earlier[at]
            views.append(
                CandidateView(
                    candidate=candidate,
                    term=_summary(named_in, candidate.term, modules),
                    target=_summary(head_model, candidate.target, modules),
                    fields=(
                        compare_fields(head_model, candidate.term, candidate.target, defaults)
                        if is_open
                        else ()
                    ),
                    needs_resolution=candidate.needs_resolution(settings.review_threshold),
                    suggests_merge=is_open
                    and candidate.scores.total >= settings.suggest_merge_threshold,
                )
            )
        views.sort(key=lambda view: (view.candidate.term, -view.candidate.scores.total))
        return CandidateListing(
            head=versions.head,
            candidates=tuple(views),
            modules=tuple(ModuleSummary(item_id, name) for item_id, name in modules.items()),
            bulk_keep_threshold=settings.bulk_keep_threshold,
        )

    async def resolve(
        self,
        candidate_id: CandidateId,
        *,
        expected_head: GitObjectId,
        request: ResolutionRequest,
        actor: UserId,
    ) -> tuple[TermCandidate, ChangeSetView]:
        candidate = await self._candidate(candidate_id)
        await self._require_deciding(candidate.change_set_id)
        resolved = candidate.with_state(
            CandidateEvent.RESOLVE, actor=actor, at=self._context.now(), reason=request.reason
        )
        change_set_id = candidate.change_set_id
        versions = await self._project_change_sets.compared_versions(change_set_id)
        if versions.head != expected_head:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set has a newer head; read it again.",
                details={"change_set_id": str(change_set_id), "current_head": str(versions.head)},
            )
        _, head_model = await self._models(versions)
        term = head_model.terms.get(candidate.term)
        target = head_model.terms.get(candidate.target)
        if term is None or target is None:
            _refuse("candidate", "The term or the target is gone at this head.")
        inputs = await self._inputs(change_set_id, versions, head_model, term, target)
        plan = term_resolution_edits(inputs, request)
        result_head: GitObjectId | None = None
        try:
            if plan.edits:
                view = await self._project_change_sets.commit_item_edits(
                    change_set_id,
                    expected_head=expected_head,
                    edits=plan.edits,
                    actor=actor,
                    run_checks=False,
                    admit_pins=NO_LIBRARY_PINS,
                )
                result_head = view.diff.head if view.diff.head != expected_head else None
            resolved = replace(
                resolved,
                resolution=Resolution(
                    request=request,
                    target=candidate.target,
                    resolved_head=expected_head,
                    result_head=result_head,
                    report=plan.report,
                    actor=actor,
                    at=self._context.now(),
                ),
            )
            await self._context.records.term_candidates.replace(resolved)
        finally:
            if result_head is not None:
                await self._project_change_sets.run_checks(change_set_id)
        return resolved, await self._project_change_sets.change_set_view(change_set_id)

    async def rename_term(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        term: str,
        new_iri: str,
        actor: UserId,
    ) -> ChangeSetView:
        """A curator's rename of a term's IRI on the reviewed head: one commit that rewrites
        it in every module and in the change set's own items."""
        versions = await self._project_change_sets.compared_versions(change_set_id)
        _, head_model = await self._models(versions)
        renamed = head_model.terms.get(term)
        if renamed is None:
            _refuse("term", "The term is not declared at this head.")
        if new_iri in head_model.terms or not _ABSOLUTE_IRI.match(new_iri):
            _refuse("new_iri", "The new IRI must be an absolute IRI no term has yet.")
        inputs = await self._inputs(change_set_id, versions, head_model, renamed, renamed)
        plan = term_rename_edits(inputs, new_iri)
        return await self._project_change_sets.commit_item_edits(
            change_set_id,
            expected_head=expected_head,
            edits=plan.edits,
            actor=actor,
            admit_pins=NO_LIBRARY_PINS,
        )

    async def dismiss(
        self, candidate_id: CandidateId, *, reason: str, actor: UserId
    ) -> TermCandidate:
        if not reason.strip():
            _refuse("reason", "Dismissing a proposal needs a reason.")
        candidate = await self._candidate(candidate_id)
        await self._require_deciding(candidate.change_set_id)
        dismissed = candidate.with_state(
            CandidateEvent.DISMISS, actor=actor, at=self._context.now(), reason=reason
        )
        await self._context.records.term_candidates.replace(dismissed)
        return dismissed

    def _field_defaults(self) -> FieldDefaults:
        settings = self._context.candidates
        return FieldDefaults(
            by_predicate={p: FieldAction(a.value) for p, a in settings.field_defaults.items()},
            other=FieldAction(settings.other_fields.value),
        )

    async def _require_deciding(self, change_set_id: ChangeSetId) -> None:
        """Proposals are made and decided only while the change set takes commits, as the
        review's served `edit` and `propose_candidate` say: a closed one takes no more."""
        record, _ = await self._project_change_sets.project_change_set(change_set_id)
        if record.state not in STATES_THAT_TAKE_COMMITS:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                f"A change set that is {record.state.value} takes no more decisions.",
                details={"state_machine": "change_set", "state": record.state.value},
            )

    async def _candidate(self, candidate_id: CandidateId) -> TermCandidate:
        await self._context.records.ensure_ready()
        candidate = await self._context.records.term_candidates.find(candidate_id)
        if candidate is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No candidate proposal has this ID.",
                details={"resource_kind": "term_candidate", "candidate_id": str(candidate_id)},
            )
        return candidate

    async def _models(self, versions: ComparedVersions) -> tuple[ModelGraph, ModelGraph]:
        collection_id = versions.collection_id
        return (
            await self._ontology.model_graph(CollectionVersionRef(collection_id, versions.base)),
            await self._ontology.model_graph(CollectionVersionRef(collection_id, versions.head)),
        )

    async def _inputs(
        self,
        change_set_id: ChangeSetId,
        versions: ComparedVersions,
        head_model: ModelGraph,
        term: OntologyTerm,
        target: OntologyTerm,
    ) -> ResolutionInputs:
        touched = set(await self._project_change_sets.touched_items(change_set_id))
        context = self._context
        codec = context.item_files

        def read() -> ResolutionInputs:
            store = context.open_store(versions.collection_id)
            rdf_items: list[RdfItemState] = []
            text_items: list[TextItemState] = []
            for module in head_model.modules:
                rdf_items.append(  # noqa: PERF401 - every module, then the touched items
                    RdfItemState(
                        item_id=module.reference.item_id,
                        kind=ProjectItemKind.ONTOLOGY_MODULE,
                        name=module.name,
                        blob=module.reference.version,
                        content=OntologyModuleContent(
                            kind="ontology_module", name=module.name, turtle=""
                        ),
                        triples=module.graph.triples,
                        prefixes=module.prefixes,
                        in_change_set=any(
                            item.item_id == module.reference.item_id for item in touched
                        ),
                    )
                )
            for stored in list_item_files(store, versions.head):
                if stored.location not in touched:
                    continue
                kind, blob = stored.location.kind, stored.file.blob
                content = required_blob(store, blob)
                if kind is ProjectItemKind.SHAPES:
                    parsed = codec.rdf.parse(content)
                    header = parsed.header
                    rdf_items.append(
                        RdfItemState(
                            item_id=header.item_id,
                            kind=kind,
                            name=header.name,
                            blob=blob,
                            content=ShapesContent.model_validate(
                                {
                                    "kind": "shapes",
                                    "name": header.name,
                                    "turtle": "",
                                    "inference": header.inference,
                                    **({"graph": header.graph} if header.graph else {}),
                                }
                            ),
                            triples=parsed.graph.triples,
                            prefixes=parsed.prefixes,
                            in_change_set=True,
                        )
                    )
                    continue
                if kind not in {
                    ProjectItemKind.FEW_SHOT_EXAMPLE,
                    ProjectItemKind.COMPETENCY_QUESTION,
                    ProjectItemKind.LABEL_LIST,
                }:
                    continue
                version = codec.item_version(VersionRef(stored.location.item_id, blob), content)
                item_content = getattr(version, "content", None)
                if isinstance(item_content, FewShotExampleContent):
                    parsed_output = codec.rdf.syntax.parse_turtle(
                        item_content.output_turtle.encode(),
                        maximum_triples=codec.rdf.limits.maximum_item_triples,
                    )
                    rdf_items.append(
                        RdfItemState(
                            item_id=stored.location.item_id,
                            kind=kind,
                            name=item_content.name,
                            blob=blob,
                            content=item_content,
                            triples=codec.rdf.graph_of_turtle(item_content.output_turtle).triples,
                            prefixes=parsed_output.prefixes,
                            in_change_set=True,
                        )
                    )
                elif isinstance(item_content, CompetencyQuestionContent | LabelListContent):
                    name = (
                        item_content.question
                        if isinstance(item_content, CompetencyQuestionContent)
                        else item_content.name
                    )
                    text_items.append(
                        TextItemState(
                            item_id=stored.location.item_id,
                            name=name,
                            blob=blob,
                            content=item_content,
                        )
                    )
            return ResolutionInputs(
                term=term,
                target=target,
                rdf_items=tuple(rdf_items),
                text_items=tuple(text_items),
                field_defaults=self._field_defaults(),
                maximum_listed_triples=context.maximum_listed_diff_triples,
            )

        return await in_worker_thread(read)


def _summary(model: ModelGraph, iri: str, modules: dict[ItemId, str]) -> TermSummary | None:
    term = model.terms.get(iri)
    if term is None:
        return None
    english = [label.text for label in term.labels if label.language in {None, "en"}]
    names = english or [label.text for label in term.labels]
    label = names[0] if names else None
    return TermSummary(
        iri=iri,
        kind=term.kind.value,
        label=label,
        module=term.module.item_id,
        module_name=modules.get(term.module.item_id, ""),
    )


def _refuse(field: str, message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": field})
