"""Extraction results: recording a Thread output that is data, curating it, reading it
(K-1, K-2, K-6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.domain.accepted_data import (
    AcceptedInstanceData,
    AcceptedStatement,
    StatementRef,
)
from dmw.data.knowledge.domain.curation import (
    AcceptanceSubject,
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
from dmw.data.knowledge.domain.result_keys import ResultKey, ResultReference
from dmw.data.knowledge.domain.source_updates import CarriedAnchor, carried_facts
from dmw.data.knowledge.domain.values import CurationDecisionId
from dmw.data.knowledge.graphs.instance_assertions import statement_quads
from dmw.data.knowledge.graphs.packages import (
    ExtractionGraphs,
    PackageFormat,
    extraction_graphs,
    serialise_package,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri, canonical_n_triples, term_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
    from dmw.kernel.rdf import Quad
    from dmw.kernel.refs import VersionRef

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
        await context.store.replace_graphs(self._graph_quads(facts.key, graphs))
        return RecordedExtraction(record, created=True)

    async def impact_candidates(self, project_id: ProjectId) -> list[ExtractionRecord]:
        """All accepted results, without the UI listing limit."""
        return await self._context.records.extractions.list_of_project(
            project_id,
            state=CurationState.ACCEPTED,
            limit=None,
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

    async def decide(
        self,
        source: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
    ) -> DecidedExtraction:
        """Decide after the caller checked the result's curation scope (K-9a).
        A merge follows proposed bases to the accepted head, then closes newer
        proposals and included bases with conditional decisions (K-9b). With the key of
        the Thread answer that decides it, an answer repeated after a stop finds its
        decision instead of deciding again (ADR-0026 slice 3a), and closes what that
        acceptance left open before it returns: the acceptance is the commit point, its
        closures follow it.
        """
        record = await self.view(source)
        recorded = None if answer_key is None else record.decision_of_answer(answer_key)
        if recorded is not None:
            acceptance = record.acceptance
            if acceptance is None or acceptance.decision_id != recorded.decision_id:
                return DecidedExtraction(record)
            return await self._close_lineage(record, acceptance)
        lineage_records = await self.lineage(source)
        lineage = lineage_of(record.facts)
        if kind is CurationDecisionKind.ACCEPT and lineage is not None:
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
            )
        except ValueError as error:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Rejecting or withdrawing needs a comment that says why.",
                details={"field": "comment"},
            ) from error
        decided = await self._context.records.extractions.decide(record, decision)
        if kind is not CurationDecisionKind.ACCEPT:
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
        return None if lineage is None else await self._accepted_head_of(lineage)

    async def _accepted_head_of(self, lineage: str) -> ExtractionRecord | None:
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

    async def accepted_instance_data(
        self, project_id: ProjectId, document: VersionRef | None = None
    ) -> AcceptedInstanceData:
        """The accepted head of each instance-data lineage of the project, with what it
        asserts, statement by statement: the `accepted_instance_data@1` selector's value
        (K-9); with `document`, only the heads recorded on that exact document version and
        what they say there, `@2`'s value. All of them: the listing limit of the pages is no
        limit of what a tool reads, and module C hands them on by reference."""
        if document is None:
            heads = accepted_heads(
                await self._context.records.extractions.list_of_project(
                    project_id, state=CurationState.ACCEPTED, limit=None, instance_data_only=True
                )
            )
        else:
            heads = await self.accepted_on_document(project_id, document)
        statements = tuple(
            AcceptedStatement(
                reference=str(StatementRef(head.facts.key, number)),
                n_triples=canonical_n_triples(quads).decode(),
            )
            for head in heads
            for number in _statement_numbers(head.facts)
            if (quads := self._statement_quads(head.facts, number, document))
        )
        return AcceptedInstanceData(
            results=tuple(str(head.facts.key) for head in heads), statements=statements
        )

    async def accepted_on_document(
        self, project_id: ProjectId, document: VersionRef
    ) -> list[ExtractionRecord]:
        """The accepted instance data on one exact document version: the head of each whole
        lineage a record of the document belongs to, of those heads the ones that name this
        version, by result key. A correction that left the document out is the head, so an
        older accepted revision that named it is not read (BA15C-01). What a tool reads
        (`accepted_instance_data@2`) and what the document's page shows (F94)."""
        lineages = {
            lineage
            for record in await self._context.records.extractions.list_of_document(
                project_id, document.item_id, limit=None
            )
            if (lineage := lineage_of(record.facts)) is not None
            and record.facts.instance_data is not None
        }
        heads = []
        for lineage in sorted(lineages):
            head = await self._accepted_head_of(lineage)
            if head is not None and str(document) in (
                head.facts.documents or (head.facts.document,)
            ):
                heads.append(head)
        return sorted(heads, key=lambda head: str(head.facts.key))

    async def accepted_statement(self, reference: str, document: VersionRef | None) -> str:
        """One statement of accepted instance data, as `accepted_instance_data` gave it, read
        again by reference: what the result recorded, whatever became of it since."""
        statement = StatementRef.parse(reference)
        facts = (await self.view(statement.result)).facts
        quads = (
            self._statement_quads(facts, statement.number, document)
            if statement.number in _statement_numbers(facts)
            else []
        )
        if not quads:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No such statement of instance data.",
                details={"resource_kind": "statement"},
            )
        return canonical_n_triples(quads).decode()

    def _statement_quads(
        self, facts: ExtractionFacts, number: int, document: VersionRef | None
    ) -> list[Quad]:
        return statement_quads(
            facts,
            self._context.mapping_for(facts.project_id),
            self._context.iris,
            number,
            document=document,
        )

    def graphs(self, record: ExtractionRecord) -> ExtractionGraphs:
        """The result's graphs under the mapping and IRI base in force."""
        return self._graphs(record.facts)

    def serialise(self, record: ExtractionRecord, package_format: PackageFormat) -> bytes:
        """The result's two graphs, canonically serialised."""
        graphs = self._graphs(record.facts)
        return serialise_package([*graphs.assertion, *graphs.provenance], package_format)

    async def ensure_in_store(self, records: Sequence[ExtractionRecord]) -> None:
        """Write again the graphs the store lost; it is rebuilt from the records (K-6)."""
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
        for record in records:
            source = record.facts.key
            if {iris.extraction(source), iris.provenance_graph(source)} & missing:
                await self._context.store.replace_graphs(
                    self._graph_quads(source, self._graphs(record.facts))
                )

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


def _statement_numbers(facts: ExtractionFacts) -> range:
    """The numbers of the result's statements; none for an annotation result."""
    return range(1, len(facts.instance_data.statements) + 1 if facts.instance_data else 1)
