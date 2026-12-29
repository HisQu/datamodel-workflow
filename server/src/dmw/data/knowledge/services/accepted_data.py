"""Accepted instance data, statement by statement (K-9): what the project's accepted results
assert, for the whole project or on one exact document version, and each statement again by
reference. What a tool's `accepted_instance_data` input is frozen as, and what a document's
page shows (F94)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.data.knowledge.domain.accepted_data import AcceptedInstanceData, AcceptedStatement
from dmw.data.knowledge.domain.curation import CurationState, ExtractionRecord
from dmw.data.knowledge.domain.lineages import accepted_heads, lineage_of
from dmw.data.knowledge.domain.vita_assembly import VitaPart, assemble_vita, vita_statements
from dmw.data.knowledge.graphs.instance_assertions import (
    instance_statement_quads,
    named_under,
    naming_lineage,
)
from dmw.data.knowledge.services.encoding import resolve_encoding
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.refs import StatementRef, ThreadEntryRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts, InstanceDataFacts
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.extractions import Extractions
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.rdf import Quad
    from dmw.kernel.refs import ResultKey, VersionRef


@final
class AcceptedData:
    __slots__ = ("_context", "_extractions")

    def __init__(self, context: KnowledgeContext, extractions: Extractions) -> None:
        self._context = context
        self._extractions = extractions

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
            for encoding in (resolve_encoding(self._context, head),)
            for number in _statement_numbers(head.facts)
            if (quads := encoding.statement(number, document))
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
            head = await self._extractions.accepted_head_of_lineage(project_id, lineage)
            if head is not None and str(document) in (
                head.facts.documents or (head.facts.document,)
            ):
                heads.append(head)
        return sorted(heads, key=lambda head: str(head.facts.key))

    def assertions_on_document(self, record: ExtractionRecord, document: VersionRef) -> list[Quad]:
        """The existing graph encoder's statements and targets on this exact document."""
        encoding = resolve_encoding(self._context, record)
        return [
            quad
            for number in _statement_numbers(record.facts)
            for quad in encoding.statement(number, document)
        ]

    def draft_on_document(
        self, project_id: str, source: ResultKey, instance: InstanceDataFacts, document: VersionRef
    ) -> list[Quad]:
        """A Run's draft output on this exact document, written as recording it under
        `source` would write it (M4): the regest view reads drafts and results alike."""
        mapping = self._context.mapping_for(project_id)
        return [
            quad
            for number in range(1, len(instance.statements) + 1)
            for quad in instance_statement_quads(
                source, instance, mapping, self._context.iris, number, document=document
            )
        ]

    @staticmethod
    def check_vita_parts(parts: Sequence[InstanceDataFacts]) -> None:
        """A vita rendered as a single result can only refer to one data model version."""
        if len({part.model for part in parts}) > 1:
            raise DmwError(
                ErrorCode.REQUEST_VALIDATION_FAILED, "A vita's parts share one data model."
            )

    def vita_on_document(
        self,
        project_id: str,
        parts: Sequence[tuple[ResultKey, InstanceDataFacts]],
        vita: VersionRef,
    ) -> tuple[InstanceDataFacts, list[Quad]]:
        """A vita's parts, in plan order, as the one result their assembly makes (W-14), written
        as a draft under the first: merged as the batch's manifest merges them, so the numbers
        match its membership, each statement's individuals kept as the first part that says
        it names them."""
        self.check_vita_parts([part for _, part in parts])
        instance = self.vita_instance(parts, vita)
        return instance, self.draft_on_document(project_id, parts[0][0], instance, vita)

    def vita_instance(
        self, parts: Sequence[tuple[ResultKey, InstanceDataFacts]], vita: VersionRef
    ) -> InstanceDataFacts:
        """Assemble the statements without serialising their graph for a reader of verdicts."""
        merged = assemble_vita(
            str(vita),
            (),
            [
                VitaPart(str(source), str(source), vita_statements(str(vita), data.statements))
                for source, data in parts
            ],
        )
        order = [str(source) for source, _ in parts]
        lineages = {
            str(source): naming_lineage(ThreadEntryRef(source.thread_id, source.entry_number), data)
            for source, data in parts
        }
        statements = tuple(
            named_under(statement, lineages[min(members, key=order.index)], self._context.iris)
            for statement, members in zip(merged.statements, merged.membership, strict=True)
        )
        return parts[0][1].model_copy(update={"entity_root": None, "statements": statements})

    def named_result(self, source: ResultKey, data: InstanceDataFacts) -> InstanceDataFacts:
        """One result's statements with each individual it creates named by its stable IRI
        (Q-118), as its regest view shows it and as `vita_instance` names an assembled vita's."""
        lineage = naming_lineage(ThreadEntryRef(source.thread_id, source.entry_number), data)
        statements = tuple(named_under(s, lineage, self._context.iris) for s in data.statements)
        return data.model_copy(update={"statements": statements})

    async def accepted_statement(self, reference: str, document: VersionRef | None) -> str:
        """One statement of accepted instance data, as `accepted_instance_data` gave it, read
        again by reference: what the result recorded, whatever became of it since."""
        statement = StatementRef.parse(reference)
        record = await self._extractions.view(statement.result)
        quads = (
            resolve_encoding(self._context, record).statement(statement.number, document)
            if statement.number in _statement_numbers(record.facts)
            else []
        )
        if not quads:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No such statement of instance data.",
                details={"resource_kind": "statement"},
            )
        return canonical_n_triples(quads).decode()


def _statement_numbers(facts: ExtractionFacts) -> range:
    """The numbers of the result's statements; none for an annotation result."""
    return range(1, len(facts.instance_data.statements) + 1 if facts.instance_data else 1)
