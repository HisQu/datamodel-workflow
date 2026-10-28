"""Fictional knowledge records for the record-store contract, at the precision D records."""

from __future__ import annotations

from typing import Final

from dmw.data.knowledge.companion_admissions.models import (
    Admission,
    CompanionProposal,
    CompanionProposalId,
    HumanBinding,
    ProposalForm,
    SubmittedBy,
)
from dmw.data.knowledge.domain.curation import (
    CurationDecision,
    CurationDecisionKind,
    CurationState,
    ExtractionRecord,
    GraphDigests,
)
from dmw.data.knowledge.domain.datasets import (
    DatasetMetadata,
    DatasetRecord,
    DatasetRelease,
    DatasetVersion,
)
from dmw.data.knowledge.domain.exports import ExportRecord, ExportState
from dmw.data.knowledge.domain.values import (
    CurationDecisionId,
    DatasetId,
    ExportId,
    PublicationId,
    recorded_time,
)
from dmw.data.knowledge.graphs.mapping import load_provenance_mapping
from dmw.data.knowledge.researchspace.domain import Publication, PublicationState
from tests.data.knowledge import fictional_facts as fictional

AT: Final = recorded_time(fictional.AT)
"""A time as D records it; the fictional facts' time has microseconds."""
DIGEST: Final = "sha256:" + "a" * 64
CAPTURE_DIGEST: Final = "sha256-jcs:" + "b" * 64
APP: Final = "fictional-rs"
METADATA: Final = DatasetMetadata(
    title="Fictional persons", description="", licence="CC0-1.0", keywords=()
)


def extraction(*, output_entry: int = 7) -> ExtractionRecord:
    return ExtractionRecord(
        facts=fictional.agent_facts(output_entry=output_entry),
        state=CurationState.PROPOSED,
        digests=GraphDigests(mapping_version="1", assertion=DIGEST, provenance=DIGEST, quads=1),
        recorded_at=AT,
        decisions=(),
    )


def decision(record: ExtractionRecord, kind: CurationDecisionKind) -> CurationDecision:
    return CurationDecision(
        decision_id=str(CurationDecisionId.generate()),
        extraction=str(record.facts.key),
        kind=kind,
        curator=fictional.REVIEWER,
        comment="Fictional reason.",
        at=AT,
    )


def dataset() -> DatasetRecord:
    return DatasetRecord(
        dataset_id=str(DatasetId.generate()),
        project_id=fictional.PROJECT,
        metadata=METADATA,
        created_by=fictional.REVIEWER,
        created_at=AT,
        updated_at=AT,
        latest_version=0,
    )


def version(dataset_id: DatasetId, number: int, *, title: str) -> DatasetVersion:
    return DatasetVersion(
        release=DatasetRelease(
            dataset_id=str(dataset_id),
            number=number,
            project_id=fictional.PROJECT,
            metadata=METADATA.model_copy(update={"title": title}),
            members=(),
            decisions=(),
            mapping=load_provenance_mapping(""),
            iri_base="https://example.invalid/dmw",
            created_by=fictional.REVIEWER,
            created_at=AT,
        ),
        package_digest=DIGEST,
        package_quads=0,
    )


def export() -> ExportRecord:
    return ExportRecord(
        export_id=str(ExportId.generate()),
        dataset_id=str(DatasetId.generate()),
        version=1,
        project_id=fictional.PROJECT,
        target_id="fictional-target",
        target_kind="directory",
        state=ExportState.REQUESTED,
        requested_by=fictional.REVIEWER,
        requested_at=AT,
        finished_at=None,
        package_digest=DIGEST,
        graphs=(),
        problem=None,
    )


def publication() -> Publication:
    return Publication(
        publication_id=str(PublicationId.generate()),
        project_id=fictional.PROJECT,
        dataset_id=str(DatasetId.generate()),
        version=1,
        state=PublicationState.REQUESTED,
        requested_by=fictional.REVIEWER,
        requested_at=AT,
        finished_at=None,
        export_id=None,
        configuration_digest=None,
        problem=None,
    )


def admission(capture_id: str) -> Admission:
    """A fresh proposal ID each call: two calls are two proposals of one capture."""
    return Admission(
        proposal=CompanionProposal(
            proposal_id=str(CompanionProposalId.generate()),
            app_id=APP,
            payload_digest=CAPTURE_DIGEST,
            updates_digest=CAPTURE_DIGEST,
            project_id=fictional.PROJECT,
            dataset_id=str(DatasetId.generate()),
            publication_version=1,
            publication_digest=DIGEST,
            export_record_id=str(ExportId.generate()),
            target_id="fictional-target",
            base_results=(),
            additions=(),
            deletions=(),
            preconditions=(),
            human_binding=HumanBinding(
                issuer="https://example.invalid/issuer",
                subject="fictional-person",
                user_id=fictional.REVIEWER,
            ),
            submitted_by=SubmittedBy(app_id=APP, software="dmw-rs-gateway/1"),
            delegation_ref=capture_id,
            captured_at=AT,
            received_at=AT,
            route="modelling",
            corrected_statements=None,
            evidence=(),
            view=None,
            form=ProposalForm(marker_graph="https://example.invalid/marker"),
            edit_kind="modelling",
            model_versions=(),
            mapping_version="1",
        )
    )
