"""A fictional instance result, model release and form save."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Final

from dmw.data import (
    CurationDecisionKind,
    DatasetId,
    DatasetMetadata,
    ExportState,
    InstanceDataFacts,
    ModelModule,
    RecordedEvidence,
    RecordedStatement,
    SourceDocument,
)
from dmw.data.knowledge.companion_admissions.models import CaptureActor, CompanionCapture
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import OWL, RDF_TYPE, RDFS
from dmw.kernel.refs import VersionRef
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import new_dataset, next_version
from tests.data.knowledge.passing_release_checks import PassingReleaseChecks
from tests.fictional_ontologies import FICTIONAL_NAMESPACE

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.data import DatasetVersion, ExtractionFacts, KnowledgeData
    from dmw.kernel.refs import CollectionVersionRef

EX: Final = FICTIONAL_NAMESPACE
EDITOR: Final = UserId.parse(fictional.REVIEWER)
TARGET: Final = "companion-test"


def instance_facts(*, entry: int = 7, entity_root: str | None = None) -> ExtractionFacts:
    evidence = RecordedEvidence(
        segment=f"{fictional.DOCUMENT}#entry.1", start=0, end=14, quote="Ada of Elsewhy"
    )
    return fictional.agent_facts(output_entry=entry).model_copy(
        update={
            "label_list": None,
            "annotations": (),
            "labels": (),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                entity_root=entity_root,
                statements=(
                    RecordedStatement(
                        triples=(f"<urn:dmw:entity:ada> <{RDF_TYPE.value}> <{EX}Person> .",),
                        evidence=(evidence,),
                        note="type",
                    ),
                    RecordedStatement(
                        triples=(f'<urn:dmw:entity:ada> <{RDFS["label"].value}> "Ada"@en .',),
                        evidence=(evidence,),
                        note="name evidence",
                    ),
                    RecordedStatement(
                        triples=(f"<urn:dmw:entity:ada> <{EX}livesIn> <urn:dmw:entity:town> .",),
                        evidence=(evidence,),
                        note="role evidence",
                    ),
                ),
            ),
        }
    )


class FictionalReleaseSources(PassingReleaseChecks):
    async def model_modules(
        self, content_version: CollectionVersionRef, *, blank_node: Callable[[VersionRef, str], Iri]
    ) -> Sequence[ModelModule]:
        del blank_node
        assert str(content_version) == fictional.CONTENT_VERSION
        return (
            ModelModule(
                reference=VersionRef.parse(fictional.CONTENT_VERSION),
                triples=(
                    (Iri(f"{EX}Person"), RDF_TYPE, OWL["Class"]),
                    (Iri(f"{EX}Person"), RDFS["label"], Literal("Person", language="en")),
                    (Iri(f"{EX}livesIn"), RDF_TYPE, OWL["ObjectProperty"]),
                ),
            ),
        )

    async def source_document(self, reference: VersionRef) -> SourceDocument:
        return SourceDocument(
            reference=reference, key="fictional", text="Ada of Elsewhy", segments=()
        )


async def published(knowledge: KnowledgeData) -> DatasetVersion:
    knowledge.release_sources.attach(FictionalReleaseSources())
    facts = instance_facts()
    sources = [facts]
    for source in sources:
        await knowledge.extractions.record(source)
        await knowledge.extractions.decide(
            source.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=EDITOR
        )
    dataset = await new_dataset(
        knowledge,
        ProjectId.parse(fictional.PROJECT),
        DatasetMetadata(
            title="Fictional companions", description="", licence="CC-BY-4.0", keywords=()
        ),
        EDITOR,
    )
    version = await next_version(
        knowledge,
        DatasetId.parse(dataset.dataset_id),
        members=[source.source for source in sources],
        expected_latest_version=0,
        actor=EDITOR,
    )
    receipt = await knowledge.exports.push(version, target_id=TARGET, actor=EDITOR)
    assert receipt.state is ExportState.SUCCEEDED
    return version


def capture(marker: str, *updates: str) -> CompanionCapture:
    return CompanionCapture(
        schema="dmw-companion-capture/1",
        capture_id=str(uuid.uuid4()),
        actor=CaptureActor(issuer="https://fictional.invalid/rs", subject="fictional-editor"),
        captured_at=fictional.AT,
        marker_graph=marker,
        repository="default",
        updates=updates,
        software="dmw-rs-gateway/test",
        page="https://fictional.invalid/person",
    )


def replace_value(marker: str, subject: str, predicate: str, old: str, new: str) -> str:
    return (
        f"DELETE DATA {{ GRAPH <{marker}> {{ <{subject}> <{predicate}> {old} . }} }}; "
        f"INSERT DATA {{ GRAPH <{marker}> {{ <{subject}> <{predicate}> {new} . }} }}"
    )
