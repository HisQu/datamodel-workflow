"""Extraction results: recording a Thread output that is data, curating it, reading it
(K-1, K-2, K-6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.domain.bulk_decisions import bulk_refusal, refused_together, replay_refusal
from dmw.data.knowledge.domain.curation import (
    AcceptanceSubject,
    BulkMark,
    CurationDecision,
    CurationDecisionKind,
    CurationState,
    ExtractionRecord,
)
from dmw.data.knowledge.domain.facts import CarriedForwardGeneration
from dmw.data.knowledge.domain.lineages import (
    accepted_head,
    accepted_heads,
    lineage_of,
    proposals_to_supersede,
    stale_correction,
)
from dmw.data.knowledge.domain.source_updates import CarriedAnchor, carried_facts
from dmw.data.knowledge.domain.values import CurationDecisionId
from dmw.data.knowledge.graphs.packages import (
    ExtractionGraphs,
    PackageFormat,
    extraction_graphs,
    serialise_package,
)
from dmw.data.knowledge.services.acceptance_checks import require_checks_pass
from dmw.data.knowledge.services.encoding import resolve_encoding
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri, term_text
from dmw.kernel.refs import ResultKey

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.kernel.checks import ReasoningProfile
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
    from dmw.kernel.rdf import Quad

RESOURCE_KIND: Final = "extraction"


@dataclass(frozen=True, slots=True)
class RecordedExtraction:
    record: ExtractionRecord
    created: bool
    """False when the output had been recorded before."""


@dataclass(frozen=True, slots=True)
class DecidedExtraction:
    record: ExtractionRecord
    superseded: tuple[str, ...] = ()
    skipped: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TermUse:
    """How one instance-data result uses a term."""

    record: ExtractionRecord
    individuals: int
    """Individuals typed with the term (`rdf:type`)."""
    statements: int
    """Triples whose predicate is the term."""


@final
class Extractions:
    __slots__ = ("_context",)

    def __init__(self, context: KnowledgeContext) -> None:
        self._context = context

    async def record(self, facts: ExtractionFacts) -> RecordedExtraction:
        """Record the facts of one output; the same output again returns the first record.
        The same output with other facts is `idempotency_key_conflict`: the log never
        changes, so that would be a defect worth seeing."""
        context = self._context
        existing = await context.records.extractions.find(facts.key)
        if existing is not None:
            return RecordedExtraction(_same_facts(existing, facts), created=False)
        graphs = self._graphs(facts)
        record = ExtractionRecord(
            facts=facts,
            state=CurationState.PROPOSED,
            digests=graphs.digests(context.mapping_for(facts.project_id)),
            recorded_at=context.now(),
            decisions=(),
        )
        # The record is the commit point; the store is its queryable copy (K-6).
        if not await context.records.extractions.insert(record):
            raced = await self.view(facts.key)
            return RecordedExtraction(_same_facts(raced, facts), created=False)
        await self._write_while_held([(facts.key, self._graph_quads(facts.key, graphs))])
        return RecordedExtraction(record, created=True)

    async def impact_candidates(self, project_id: ProjectId) -> list[ExtractionRecord]:
        """All accepted results, without the UI listing limit."""
        return await self._context.records.extractions.list_of_project(
            project_id, state=CurationState.ACCEPTED, limit=None
        )

    async def carry_forward(
        self,
        result_key: str,
        anchors: Mapping[int, CarriedAnchor],
        meta: CarriedForwardGeneration,
    ) -> RecordedExtraction:
        source = ResultKey.parse(result_key)
        record = await self.view(source)
        if record.state is not CurationState.ACCEPTED or meta.revises != result_key:
            raise DmwError(ErrorCode.INVALID_VALUE, "Carry-forward needs its accepted base result.")
        revision = 1
        while True:
            key = ResultKey(source.thread_id, source.entry_number, revision)
            existing = await self._context.records.extractions.find(key)
            if existing is None:
                try:
                    return await self.record(carried_facts(record.facts, anchors, meta, revision))
                except DmwError as error:
                    if error.code is not ErrorCode.IDEMPOTENCY_KEY_CONFLICT:
                        raise
                    # A concurrent carry-forward took this number. Read it, then retry.
                    continue
            generation = existing.facts.generation
            if (
                isinstance(generation, CarriedForwardGeneration)
                and generation.revises == meta.revises
                and generation.change_set_id == meta.change_set_id
            ):
                # The update and original result identify the revision. A retry's
                # clock/curator/note must not create a second carried proposal.
                return RecordedExtraction(existing, created=False)
            revision += 1

    async def decide(  # noqa: PLR0913 - keyword-only facts of one decision
        self,
        source: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
        bulk: BulkMark | None = None,
    ) -> DecidedExtraction:
        """Decide after the caller checked the result's curation scope (K-9a).
        A merge follows proposed bases to the accepted head, then closes newer
        proposals and included bases with conditional decisions (K-9b). With the key of
        the Thread answer that decides it, an answer repeated after a stop finds its
        decision instead of deciding again (ADR-0026 slice 3a), and closes what that
        acceptance left open before it returns: the acceptance is the commit point, its
        closures follow it.
        `bulk`: one decision for several results (#100), refused where `bulk_refusal` or the
        decision its answer key holds says no (`replay_refusal`); it closes nothing.
        """
        record = await self.view(source)
        recorded = None if answer_key is None else record.decision_of_answer(answer_key)
        if recorded is not None:
            if bulk is not None and (refusal := replay_refusal(recorded, bulk)) is not None:
                raise refused_together(record, refusal)
            acceptance = None if recorded.bulk is not None else record.acceptance
            if acceptance is None or acceptance.decision_id != recorded.decision_id:
                return DecidedExtraction(record)
            return await self._close_lineage(record, acceptance)
        lineage_records = await self.lineage(source)
        if bulk is not None and (refusal := bulk_refusal(record, lineage_records)) is not None:
            raise refused_together(record, refusal)
        if kind is CurationDecisionKind.ACCEPT and lineage_of(record.facts) is not None:
            stale = stale_correction(record, lineage_records)
            if stale is not None:
                raise DmwError(
                    ErrorCode.CORRECTION_BASE_STALE,
                    stale.reason,
                    details={
                        "resource_kind": RESOURCE_KIND,
                        "extraction": str(source),
                        "base": stale.base,
                        "accepted_head": stale.accepted_head,
                        "newest_proposal": stale.newest_proposal,
                    },
                )
        try:
            decision = CurationDecision(
                decision_id=str(CurationDecisionId.generate()),
                extraction=str(source),
                kind=kind,
                curator=str(curator),
                comment=comment,
                at=self._context.now(),
                answer_key=answer_key,
                bulk=bulk,
            )
        except ValueError as error:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Rejecting or withdrawing needs a comment that says why.",
                details={"field": "comment"},
            ) from error
        decided = await self._context.records.extractions.decide(record, decision)
        if kind is not CurationDecisionKind.ACCEPT or bulk is not None:
            return DecidedExtraction(decided)
        return await self._close_lineage(decided, decision, lineage_records)

    async def _close_lineage(
        self,
        accepted: ExtractionRecord,
        acceptance: CurationDecision,
        lineage_records: Sequence[ExtractionRecord] | None = None,
    ) -> DecidedExtraction:
        """Close the proposals the acceptance supersedes (K-9b) that are still open, each
        with a conditional decision at the acceptance's time and by its curator. Read
        again (`lineage_records` None), the lineage holds only what a stopped first call
        left open, among the results recorded by the acceptance: one recorded since, such
        as a correction of the accepted result, was never the acceptance's to close."""
        source = str(accepted.facts.key)
        if lineage_of(accepted.facts) is None:
            return DecidedExtraction(accepted)
        if lineage_records is None:
            lineage_records = [
                record
                for record in await self.lineage(accepted.facts.key)
                if record.recorded_at <= acceptance.at
            ]
        superseded: list[str] = []
        skipped: list[str] = []
        for proposal in proposals_to_supersede(accepted, lineage_records):
            target = str(proposal.record.facts.key)
            closing = CurationDecision(
                decision_id=str(CurationDecisionId.generate()),
                extraction=target,
                kind=CurationDecisionKind.SUPERSEDE,
                curator=acceptance.curator,
                comment=proposal.reason,
                at=acceptance.at,
                superseded_by=source,
            )
            try:
                await self._context.records.extractions.decide(proposal.record, closing)
            except DmwError as error:
                if error.code is not ErrorCode.ILLEGAL_STATE_TRANSITION:
                    raise
                skipped.append(target)
            else:
                superseded.append(target)
        return DecidedExtraction(accepted, tuple(superseded), tuple(skipped))

    async def claim_acceptance(
        self, source: ResultReference, *, thread_id: ThreadId, step_key: str
    ) -> AcceptanceSubject:
        """The step that decides the result (ADR-0026-D3): this one, unless another step
        claimed it first; that one is then the only place it is decided."""
        claimed = await self._context.records.extractions.claim_acceptance(
            source,
            AcceptanceSubject(
                thread_id=str(thread_id), step_key=step_key, claimed_at=self._context.now()
            ),
        )
        if claimed is None:
            raise _not_found(source)
        return claimed

    async def require_checks_pass(
        self,
        sources: Sequence[ResultReference],
        *,
        answer_key: str | None = None,
        reasoning_profile: ReasoningProfile | None = None,
    ) -> None:
        """Refuse accepting `sources` unless their instance data passes its checks together,
        in the engine's order and `reasoning_profile` (R8): one result, or every part of one
        vita (`acceptance_checks`, E3). Call it before deciding to accept. An answer that
        already decided every one of them is not checked again, so a repeat after a stop
        settles as it did."""
        records = [await self.view(source) for source in sources]
        if (
            answer_key is not None
            and records
            and all(record.decision_of_answer(answer_key) is not None for record in records)
        ):
            return
        await require_checks_pass(
            self._context.release_sources.attached, records, reasoning_profile
        )

    async def lineage(self, source: ResultReference) -> list[ExtractionRecord]:
        key = lineage_of((await self.view(source)).facts)
        return [] if key is None else await self._context.records.extractions.list_of_lineage(key)

    async def view(self, source: ResultReference) -> ExtractionRecord:
        record = await self._context.records.extractions.find(source)
        if record is None:
            raise _not_found(source)
        return record

    async def lineage_head(self, source: ResultReference) -> ExtractionRecord | None:
        """The accepted head of the lineage `source` belongs to (K-9, CP-9): what a
        correction of it must be made against. `None` for annotations or while nothing of
        the lineage is accepted."""
        lineage = lineage_of((await self.view(source)).facts)
        return None if lineage is None else await self.accepted_head_of_lineage(lineage)

    async def accepted_head_of_lineage(self, lineage: str) -> ExtractionRecord | None:
        """The accepted head of the whole lineage: every revision, whatever it names."""
        return accepted_head(await self._context.records.extractions.list_of_lineage(lineage))

    async def list_of_project(
        self,
        project_id: ProjectId,
        *,
        state: CurationState | None,
        instance_data_only: bool = False,
    ) -> list[ExtractionRecord]:
        return await self._context.records.extractions.list_of_project(
            project_id,
            state=state,
            limit=self._context.policy.maximum_listed_extractions,
            instance_data_only=instance_data_only,
        )

    async def decidable_of_project(
        self,
        project_id: ProjectId,
        *,
        startable: Callable[[ExtractionRecord], Awaitable[bool]],
    ) -> list[ExtractionRecord]:
        """The project's undecided results no acceptance step has claimed and that
        `startable` keeps (module C's rule: who may start deciding one), newest first, up to
        the listing limit: what "Accept the knowledge data" offers to pick (A8). The limit
        counts only kept results, so newer ones nobody may start never hide an older one."""
        candidates = await self._context.records.extractions.list_of_project(
            project_id, state=CurationState.PROPOSED, limit=None, unclaimed=True
        )
        limit = self._context.policy.maximum_listed_extractions
        kept: list[ExtractionRecord] = []
        for record in candidates:
            if len(kept) >= limit:
                break
            if await startable(record):
                kept.append(record)
        return kept

    async def attached_to_documents(self, project_id: ProjectId) -> list[ExtractionRecord]:
        """Every result of the project still attached to its documents, of both kinds: the
        accepted head of each lineage (an accepted revision a correction replaced is not),
        and every proposal. Unlimited: the attached-data filters count them all."""
        listed = self._context.records.extractions.list_of_project
        accepted, proposed = [
            await listed(project_id, state=state, limit=None)
            for state in (CurationState.ACCEPTED, CurationState.PROPOSED)
        ]
        return [*accepted_heads(accepted), *proposed]

    async def of_document(
        self, project_id: ProjectId, document_id: ItemId
    ) -> list[ExtractionRecord]:
        """What was recorded on any version of the document (the Documents lens): both
        kinds, every state, newest first, up to the listing limit."""
        return await self._context.records.extractions.list_of_document(
            project_id, document_id, limit=self._context.policy.maximum_listed_extractions
        )

    async def uses_of_term(self, project_id: ProjectId, term: Iri) -> list[TermUse]:
        """The instance-data results that use the term (the Data model's term lens): the
        individuals typed with it as a class, and the statements with it as a property.
        One query over the store's assertion graphs (K-6), so a class and a property are
        read alike; each result keeps its state from its record."""
        context = self._context
        records = await context.records.extractions.list_of_project(
            project_id, state=None, limit=None, instance_data_only=True
        )
        await self.ensure_in_store(records)
        by_graph = {context.iris.extraction(record.facts.key): record for record in records}
        iri = term_text(term)
        table = await context.store.select(
            "SELECT ?g (COUNT(DISTINCT ?typed) AS ?individuals) (COUNT(?used) AS ?statements) "
            f"WHERE {{ GRAPH ?g {{ {{ ?typed a {iri} }} UNION {{ ?used {iri} ?value }} }} }} "
            "GROUP BY ?g",
            graphs=list(by_graph),
            maximum_solutions=context.policy.maximum_listed_extractions,
        )
        uses = [
            TermUse(
                record=by_graph[Iri(graph[1:-1])],
                individuals=_count(individuals),
                statements=_count(statements),
            )
            for graph, individuals, statements in table.rows
            if graph is not None and Iri(graph[1:-1]) in by_graph
        ]
        return sorted(uses, key=lambda use: use.record.recorded_at, reverse=True)

    def statement_class(self, project_id: str) -> str:
        """The configured assertion class used by this project's graph encoder."""
        return self._context.mapping_for(project_id).terms.assertion_class

    def graphs(self, record: ExtractionRecord) -> ExtractionGraphs:
        """The result's original graphs, or `configuration_invalid` if unresolved."""
        return resolve_encoding(self._context, record).graphs

    def serialise(self, record: ExtractionRecord, package_format: PackageFormat) -> bytes:
        """The result's two graphs, canonically serialised."""
        graphs = self.graphs(record)
        return serialise_package([*graphs.assertion, *graphs.provenance], package_format)

    async def ensure_in_store(self, records: Sequence[ExtractionRecord]) -> None:
        """Write again the graphs the store lost; it is rebuilt from the records (K-6). Only
        for results whose records still exist, read again under the store's rebuild lock,
        which an erasure takes too: a caller that loaded a result before its erasure never
        writes its graphs back (Sol delta S14)."""
        iris = self._context.iris
        names = [
            name
            for record in records
            for name in (
                iris.extraction(record.facts.key),
                iris.provenance_graph(record.facts.key),
            )
        ]
        missing = await self._context.store.missing_graphs(names)
        lost = [
            record
            for record in records
            if {iris.extraction(record.facts.key), iris.provenance_graph(record.facts.key)}
            & missing
        ]
        await self._write_while_held(
            [
                (record.facts.key, self._graph_quads(record.facts.key, self.graphs(record)))
                for record in lost
            ]
        )

    async def _write_while_held(
        self, writes: Sequence[tuple[ResultReference, dict[Iri, Sequence[Quad]]]]
    ) -> None:
        """Write each result's graphs if its record still exists, read again under the store's
        rebuild lock, which an erasure takes too: every writer of a result's graphs goes
        through here, so none writes one back after its erasure (Sol delta S14, S15)."""
        if not writes:
            return
        async with self._context.graph_rebuilds:
            held = {
                str(record.facts.key)
                for record in await self._context.records.extractions.find_many(
                    [source for source, _graphs in writes]
                )
            }
            for source, graphs in writes:
                if str(source) in held:
                    await self._context.store.replace_graphs(graphs)

    def _graphs(self, facts: ExtractionFacts) -> ExtractionGraphs:
        return extraction_graphs(
            facts, self._context.mapping_for(facts.project_id), self._context.iris
        )

    def _graph_quads(
        self, source: ResultReference, graphs: ExtractionGraphs
    ) -> dict[Iri, Sequence[Quad]]:
        iris = self._context.iris
        return {
            iris.extraction(source): graphs.assertion,
            iris.provenance_graph(source): graphs.provenance,
        }


def _not_found(source: ResultReference) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No extraction result comes from this Thread entry.",
        details={"resource_kind": RESOURCE_KIND, "extraction": str(source)},
    )


def _count(value: str | None) -> int:
    """An aggregate's value, as the store writes it: `"3"^^<xsd:integer>`."""
    return 0 if value is None else int(value.split('"')[1])


def _same_facts(record: ExtractionRecord, facts: ExtractionFacts) -> ExtractionRecord:
    if record.facts.model_dump(mode="json") != facts.model_dump(mode="json"):
        raise DmwError(
            ErrorCode.IDEMPOTENCY_KEY_CONFLICT,
            "This Thread output was recorded as knowledge data with other facts.",
            details={"resource_kind": RESOURCE_KIND, "extraction": str(facts.key)},
        )
    return record
