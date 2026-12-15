"""Request and response bodies of the knowledge-data routes. The recorded facts, releases
and export records are module D's own models: they are exactly what is stored, so the
API shows the facts provenance is built from without a second definition.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.data import (
    AcceptanceSubject,
    AgentGeneration,
    CarriedForwardGeneration,
    CurationDecision,
    CurationState,
    DatasetId,
    DatasetMetadata,
    DatasetRecord,
    DatasetRelease,
    DatasetVersion,
    ExportRecord,
    ExtractionFacts,
    ExtractionRecord,
    HumanGeneration,
    KnowledgeIris,
    RecordedAnnotation,
    ReleaseChecks,
    SolutionTable,
    TermUse,
    named_triples,
)
from dmw.kernel.checks import CheckStatus
from dmw.kernel.rdf import term_text
from dmw.kernel.refs import SegmentRef, VersionRef


class DataBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StatementBody(DataBody):
    """One extracted statement (an annotation) with its exact source (NFR-3)."""

    number: int = Field(description="Its place in the result, counting from 1.")
    iri: str
    segment: str = Field(description="The segment version: `<item id>@<blob id>#<path>`.")
    segment_iri: str
    start: int
    end: int
    quote: str
    label: str
    label_iri: str
    ontology_terms: list[str]
    note: str


class EvidenceBody(DataBody):
    segment: str
    segment_iri: str
    start: int
    end: int
    quote: str


class InstanceStatementBody(DataBody):
    """One statement of instance data: what it says, and the spans that say it (K-9)."""

    number: int
    iri: str
    note: str
    triples: list[str] = Field(description="N-Triples lines with the individuals' stable IRIs.")
    evidence: list[EvidenceBody]


class AcceptanceStepBody(DataBody):
    """Where a result is decided: its acceptance step (ADR-0026 slice 3a, D3)."""

    thread_id: str
    step_key: str

    @classmethod
    def of(cls, subject: AcceptanceSubject | None) -> Self | None:
        return cls(thread_id=subject.thread_id, step_key=subject.step_key) if subject else None


class ExtractionSummaryBody(DataBody):
    source: str = Field(
        description="The result key: `<thread>#<entry>`, with `/r<n>` for a carried revision."
    )
    iri: str
    state: CurationState
    kind: Literal["annotations", "instance_data"]
    document: str
    label_list: str | None
    statements: int
    generation: Literal["agent_turn", "human_review", "carried_forward"]
    recorded_at: datetime
    review: AcceptanceStepBody | None = Field(
        default=None, description="Its acceptance step, once one was asked for it."
    )
    subject: str | None = Field(
        default=None,
        description="What the agent step was about: a document version, or one segment of it "
        "(`<document>#<path>`), as a vita's part; null where no agent step made it.",
    )
    process_schema: str | None = Field(
        default=None,
        description="The Workflow version whose step made it; null where the record names none.",
    )
    made_by: str = Field(
        description="Who made it: the person who asked for the agent step (else the PC's "
        "person), the reviewer, or the curator who carried it forward."
    )

    @classmethod
    def of(cls, record: ExtractionRecord, iris: KnowledgeIris) -> Self:
        facts = record.facts
        generation = facts.generation
        placement = (
            None if isinstance(generation, CarriedForwardGeneration) else generation.placement
        )
        if isinstance(generation, AgentGeneration):
            made_by = generation.requested_by or generation.host
            process_schema = generation.workflow or (placement.workflow if placement else None)
        else:
            made_by = (
                generation.reviewer
                if isinstance(generation, HumanGeneration)
                else generation.curator
            )
            process_schema = placement.workflow if placement else None
        return cls(
            subject=generation.subject if isinstance(generation, AgentGeneration) else None,
            process_schema=process_schema,
            made_by=made_by,
            source=str(facts.key),
            iri=iris.extraction(facts.key).value,
            state=record.state,
            kind="instance_data" if facts.instance_data is not None else "annotations",
            document=facts.document,
            label_list=facts.label_list,
            statements=(
                len(facts.instance_data.statements)
                if facts.instance_data is not None
                else len(facts.annotations)
            ),
            generation=facts.generation.kind,
            recorded_at=record.recorded_at,
            review=AcceptanceStepBody.of(record.acceptance_subject),
        )


class ExtractionListBody(DataBody):
    items: list[ExtractionSummaryBody]


class DocumentResultBody(ExtractionSummaryBody):
    """A result on a document, for its page: an annotation result carries its spans, so the
    page draws them as the Thread does; an instance-data result opens on its own page."""

    documents: list[str] = Field(description="A batch's document versions; empty otherwise.")
    annotations: list[RecordedAnnotation]
    run_title: str | None = Field(
        default=None, description="Its Run's title; null where the caller doesn't read the Run."
    )

    @classmethod
    def of_document(
        cls, record: ExtractionRecord, iris: KnowledgeIris, run_title: str | None = None
    ) -> Self:
        summary = ExtractionSummaryBody.of(record, iris)
        return cls(
            **summary.model_dump(),
            documents=list(record.facts.documents),
            annotations=list(record.facts.annotations),
            run_title=run_title,
        )


class DocumentResultListBody(DataBody):
    items: list[DocumentResultBody] = Field(description="Newest first.")


class TermUseBody(ExtractionSummaryBody):
    """An instance-data result that uses a term."""

    individuals: int = Field(description="Its individuals typed with the term.")
    term_statements: int = Field(description="Its triples whose predicate is the term.")

    @classmethod
    def of_use(cls, use: TermUse, iris: KnowledgeIris) -> Self:
        summary = ExtractionSummaryBody.of(use.record, iris)
        return cls(
            **summary.model_dump(), individuals=use.individuals, term_statements=use.statements
        )


class TermUseListBody(DataBody):
    items: list[TermUseBody] = Field(description="Newest first.")


class PendingProposalBody(DataBody):
    source: str
    by: str
    recorded_at: datetime
    newer: bool


class LineageBody(DataBody):
    accepted_head: str | None = None
    pending: list[PendingProposalBody] = Field(default_factory=list)


class ExtractionBody(DataBody):
    lineage: LineageBody = Field(default_factory=LineageBody)
    working_state_of: str | None = None
    superseded: list[str] = Field(default_factory=list)
    skipped: list[str] = Field(default_factory=list)
    source: str
    iri: str
    provenance_graph: str
    state: CurationState
    recorded_at: datetime
    facts: ExtractionFacts = Field(description="Every recorded fact the provenance comes from.")
    statements: list[StatementBody]
    instance_statements: list[InstanceStatementBody] = Field(
        default_factory=list, description="The statements of instance data; empty otherwise."
    )
    decisions: list[CurationDecision]
    mapping_version: str
    assertion_digest: str
    provenance_digest: str
    can_decide: bool = Field(
        description="The caller curates the result's label list or project knowledge data."
    )
    review: AcceptanceStepBody | None = Field(
        default=None, description="Its acceptance step, once one was asked for it."
    )

    @classmethod
    def of(cls, record: ExtractionRecord, iris: KnowledgeIris, *, can_decide: bool) -> Self:
        facts = record.facts
        source = facts.key
        label_list = VersionRef.parse(facts.label_list) if facts.label_list else None
        terms = {label.key: list(label.ontology_terms) for label in facts.labels}
        return cls(
            source=str(source),
            iri=iris.extraction(source).value,
            provenance_graph=iris.provenance_graph(source).value,
            state=record.state,
            recorded_at=record.recorded_at,
            facts=facts,
            working_state_of=(
                facts.generation.reviewer if isinstance(facts.generation, HumanGeneration) else None
            ),
            statements=[
                StatementBody(
                    number=number,
                    iri=iris.annotation(source, number).value,
                    segment=annotation.segment,
                    segment_iri=iris.segment(SegmentRef.parse(annotation.segment)).value,
                    start=annotation.start,
                    end=annotation.end,
                    quote=annotation.quote,
                    label=annotation.label,
                    label_iri=(
                        iris.label(label_list, annotation.label).value if label_list else ""
                    ),
                    ontology_terms=terms.get(annotation.label, []),
                    note=annotation.note,
                )
                for number, annotation in enumerate(facts.annotations, start=1)
            ],
            instance_statements=_instance_statements(record, iris),
            decisions=list(record.decisions),
            mapping_version=record.digests.mapping_version,
            assertion_digest=record.digests.assertion,
            provenance_digest=record.digests.provenance,
            can_decide=can_decide and record.state is CurationState.PROPOSED,
            review=AcceptanceStepBody.of(record.acceptance_subject),
        )


def _instance_statements(
    record: ExtractionRecord, iris: KnowledgeIris, document: VersionRef | None = None
) -> list[InstanceStatementBody]:
    """Its statements by their numbers in the result; with `document`, those said on that
    version, with only their spans there (as `accepted_instance_data@2` reads them)."""
    instance = record.facts.instance_data
    if instance is None:
        return []
    source = record.facts.key
    named = named_triples(record.facts, iris)
    statements = [
        (number, statement, spans)
        for number, statement in enumerate(instance.statements, start=1)
        if (
            spans := [
                span
                for span in statement.evidence
                if document is None or SegmentRef.parse(span.segment).document == document
            ]
        )
    ]
    return [
        InstanceStatementBody(
            number=number,
            iri=iris.statement(source, number).value,
            note=statement.note,
            triples=[
                f"{term_text(subject)} {term_text(predicate)} {term_text(value)} ."
                for subject, predicate, value in named[number - 1]
            ],
            evidence=[
                EvidenceBody(
                    segment=evidence.segment,
                    segment_iri=iris.segment(SegmentRef.parse(evidence.segment)).value,
                    start=evidence.start,
                    end=evidence.end,
                    quote=evidence.quote,
                )
                for evidence in spans
            ],
        )
        for number, statement, spans in statements
    ]


class AcceptedResultBody(DataBody):
    """One accepted instance-data result on a document version, as its page shows it."""

    source: str = Field(description="The result key, which opens the result's own page.")
    model: str = Field(description="The model version the data was written against.")
    statements: list[InstanceStatementBody] = Field(
        description="Those said on the version, by their numbers in the result."
    )

    @classmethod
    def of_document(
        cls, record: ExtractionRecord, iris: KnowledgeIris, document: VersionRef
    ) -> Self:
        instance = record.facts.instance_data
        if instance is None:
            message = "only instance data is accepted onto a document's page"
            raise ValueError(message)
        return cls(
            source=str(record.facts.key),
            model=instance.model,
            statements=_instance_statements(record, iris, document),
        )


class AcceptedResultListBody(DataBody):
    items: list[AcceptedResultBody] = Field(description="By result key.")


class SparqlRequestBody(DataBody):
    query: str = Field(min_length=1, description="A read-only SELECT or ASK query.")


class SolutionTableBody(DataBody):
    variables: list[str]
    rows: list[list[str | None]] = Field(description="Values in N-Triples form; null if unbound.")
    truncated: bool

    @classmethod
    def of(cls, table: SolutionTable) -> Self:
        return cls(
            variables=list(table.variables),
            rows=[list(row) for row in table.rows],
            truncated=table.truncated,
        )


class DatasetMetadataBody(DataBody):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20_000)
    licence: str = Field(
        min_length=1,
        max_length=500,
        description="An SPDX licence identifier, such as CC-BY-4.0, or a licence IRI.",
    )
    keywords: list[str] = Field(default_factory=list, max_length=50)

    def to_metadata(self) -> DatasetMetadata:
        return DatasetMetadata(
            title=self.title,
            description=self.description,
            licence=self.licence,
            keywords=tuple(self.keywords),
        )


class DatasetVersionSummaryBody(DataBody):
    number: int
    iri: str
    created_at: datetime
    created_by: str
    members: int
    package_digest: str
    package_quads: int
    checks_status: CheckStatus | None = Field(
        description="The release checks' status (D4); null for a version made before them, "
        "which cannot be exported."
    )
    checked_against: str | None = Field(
        description="The model version every member was checked against, or null."
    )

    @classmethod
    def of(cls, version: DatasetVersion, iris: KnowledgeIris) -> Self:
        release = version.release
        checks = version.checks
        return cls(
            number=release.number,
            iri=iris.dataset_version(DatasetId.parse(release.dataset_id), release.number).value,
            created_at=release.created_at,
            created_by=release.created_by,
            members=len(release.members),
            package_digest=version.package_digest,
            package_quads=version.package_quads,
            checks_status=checks.status if checks is not None else None,
            checked_against=checks.content_version if checks is not None else None,
        )


class DatasetBody(DataBody):
    dataset_id: str
    iri: str
    project_id: str
    metadata: DatasetMetadata
    created_by: str
    created_at: datetime
    updated_at: datetime
    latest_version: int
    versions: list[DatasetVersionSummaryBody] = Field(description="Newest first.")

    @classmethod
    def of(cls, record: DatasetRecord, versions: list[DatasetVersion], iris: KnowledgeIris) -> Self:
        return cls(
            dataset_id=record.dataset_id,
            iri=iris.dataset(DatasetId.parse(record.dataset_id)).value,
            project_id=record.project_id,
            metadata=record.metadata,
            created_by=record.created_by,
            created_at=record.created_at,
            updated_at=record.updated_at,
            latest_version=max([record.latest_version, *(v.release.number for v in versions)]),
            versions=[DatasetVersionSummaryBody.of(version, iris) for version in versions],
        )


class DatasetListBody(DataBody):
    items: list[DatasetBody] = Field(description="Without their versions; read one for those.")


class DatasetVersionBody(DataBody):
    iri: str
    release: DatasetRelease
    package_digest: str
    package_quads: int
    checks: ReleaseChecks | None = Field(
        description="The release's check report (D4): every member against one model version, "
        "and the merged release for consistency, with exactly the rules that ran. Null for a "
        "version made before the release checks, which cannot be exported."
    )

    @classmethod
    def of(cls, version: DatasetVersion, iris: KnowledgeIris) -> Self:
        release = version.release
        return cls(
            iri=iris.dataset_version(DatasetId.parse(release.dataset_id), release.number).value,
            release=release,
            package_digest=version.package_digest,
            package_quads=version.package_quads,
            checks=version.checks,
        )


class ExportRequestBody(DataBody):
    target_id: str = Field(min_length=1, max_length=63)


class ExportListBody(DataBody):
    items: list[ExportRecord]


class IriDescriptionBody(DataBody):
    """What an IRI DMW issued names, and where its content is read (K-4)."""

    iri: str
    kind: str
    reference: str | None = Field(description="The canonical reference or ID it names.")
    project_id: str | None
    api_path: str | None = Field(description="The API route that reads it, if any.")
    rdf_formats: list[str] = Field(description="Media types this IRI also answers with.")
