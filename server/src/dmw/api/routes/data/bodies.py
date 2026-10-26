"""Request and response bodies of the knowledge-data routes. The recorded facts, releases
and export records are module D's own models: they are exactly what is stored, so the
API shows the facts provenance is built from without a second definition.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from datetime import datetime
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.data import (
    CurationDecision,
    CurationDecisionKind,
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
    ReleaseChecks,
    SolutionTable,
    named_triples,
)
from dmw.kernel.checks import CheckStatus
from dmw.kernel.rdf import term_text
from dmw.kernel.refs import SegmentRef, VersionRef


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StatementBody(_Body):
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


class EvidenceBody(_Body):
    segment: str
    segment_iri: str
    start: int
    end: int
    quote: str


class InstanceStatementBody(_Body):
    """One statement of instance data: what it says, and the spans that say it (K-9)."""

    number: int
    iri: str
    note: str
    triples: list[str] = Field(description="N-Triples lines with the individuals' stable IRIs.")
    evidence: list[EvidenceBody]


class ExtractionSummaryBody(_Body):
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

    @classmethod
    def of(cls, record: ExtractionRecord, iris: KnowledgeIris) -> Self:
        facts = record.facts
        return cls(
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
        )


class ExtractionListBody(_Body):
    items: list[ExtractionSummaryBody]


class PendingProposalBody(_Body):
    source: str
    by: str
    recorded_at: datetime
    newer: bool


class LineageBody(_Body):
    accepted_head: str | None = None
    pending: list[PendingProposalBody] = Field(default_factory=list)


class ExtractionBody(_Body):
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
        )


def _instance_statements(
    record: ExtractionRecord, iris: KnowledgeIris
) -> list[InstanceStatementBody]:
    instance = record.facts.instance_data
    if instance is None:
        return []
    source = record.facts.key
    named = named_triples(record.facts, iris)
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
                for evidence in statement.evidence
            ],
        )
        for number, statement in enumerate(instance.statements, start=1)
    ]


class CurationRequestBody(_Body):
    kind: Literal[CurationDecisionKind.ACCEPT, CurationDecisionKind.REJECT]
    comment: str = Field(default="", max_length=10_000, description="Required to reject.")


class SparqlRequestBody(_Body):
    query: str = Field(min_length=1, description="A read-only SELECT or ASK query.")


class SolutionTableBody(_Body):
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


class DatasetMetadataBody(_Body):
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


class DatasetVersionSummaryBody(_Body):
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


class DatasetBody(_Body):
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


class DatasetListBody(_Body):
    items: list[DatasetBody] = Field(description="Without their versions; read one for those.")


class VersionRequestBody(_Body):
    members: list[str] = Field(
        min_length=1, description="Accepted extraction results, as `<thread>#<n>`."
    )
    expected_latest_version: int = Field(ge=0, description="0 before the first version.")


RELEASE_CHECKS_HEADER: Final = "DMW-Release-Checks"
"""On every package response: `pass`, or `unchecked` for a version made before the release
checks (D4). The package bytes cannot say it: they are fixed by the version's digest."""


def release_checks_label(version: DatasetVersion) -> str:
    return "pass" if version.checks_passed else "unchecked"


class DatasetVersionBody(_Body):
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


class ExportTargetBody(_Body):
    target_id: str
    title: str
    kind: Literal["graph_store", "directory"]


class ExportTargetListBody(_Body):
    items: list[ExportTargetBody]


class ExportRequestBody(_Body):
    target_id: str = Field(min_length=1, max_length=63)


class ExportListBody(_Body):
    items: list[ExportRecord]


class IriDescriptionBody(_Body):
    """What an IRI DMW issued names, and where its content is read (K-4)."""

    iri: str
    kind: str
    reference: str | None = Field(description="The canonical reference or ID it names.")
    project_id: str | None
    api_path: str | None = Field(description="The API route that reads it, if any.")
    rdf_formats: list[str] = Field(description="Media types this IRI also answers with.")
