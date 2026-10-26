"""A publication whose member is a carried-forward revision (K-11) admits companion saves
(found by the MVP 3 round trip: a member `<thread>#<entry>/r1` was parsed as an entry)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.data import (
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecisionKind,
    DatasetId,
    DatasetMetadata,
    ExportState,
    evidence_spans,
)
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.kernel.refs import SegmentRef
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.companion_admissions.support import (
    EDITOR,
    TARGET,
    FictionalReleaseSources,
    capture,
    instance_facts,
    replace_value,
)
from tests.data.knowledge.curation_support import new_dataset, next_version

if TYPE_CHECKING:
    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_carried_forward_revision_is_the_base_of_a_save_on_its_graph(
    knowledge: KnowledgeData,
) -> None:
    knowledge.release_sources.attach(FictionalReleaseSources())
    facts = instance_facts()
    await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=EDITOR
    )
    carried = await knowledge.extractions.carry_forward(
        str(facts.key),
        {
            index: CarriedAnchor(SegmentRef.parse(span.segment), span.start, span.end)
            for index, span in enumerate(evidence_spans(facts))
        },
        CarriedForwardGeneration(
            revises=str(facts.key),
            change_set_id=str(ChangeSetId.generate()),
            impact="unchanged",
            curator=str(EDITOR),
            at=fictional.AT,
            note="The fictional source did not change here.",
        ),
    )
    revision = carried.record.facts.key
    assert revision.revision == 1
    await knowledge.extractions.decide(
        revision, kind=CurationDecisionKind.ACCEPT, comment="", curator=EDITOR
    )
    dataset = await new_dataset(
        knowledge,
        ProjectId.parse(fictional.PROJECT),
        DatasetMetadata(
            title="Fictional revisions", description="", licence="CC0-1.0", keywords=()
        ),
        EDITOR,
    )
    version = await next_version(
        knowledge,
        DatasetId.parse(dataset.dataset_id),
        members=[revision],
        expected_latest_version=0,
        actor=EDITOR,
    )
    receipt = await knowledge.exports.push(version, target_id=TARGET, actor=EDITOR)
    assert receipt.state is ExportState.SUCCEEDED
    marker = knowledge.iris.dataset_version(DatasetId.parse(dataset.dataset_id), 1).value
    # The revision keeps the lineage's individuals (Q-118 (b)).
    entity = knowledge.iris.extracted_entity(
        facts.source.thread_id, facts.output_entry, "ada"
    ).value
    edit = capture(
        marker, replace_value(marker, entity, RDFS["label"].value, '"Ada"@en', '"Adela"@en')
    )

    admission = await knowledge.connected_apps.admit(
        edit, app_id="fictional-rs", target_id=TARGET, actor_user_id=EDITOR, now=fictional.AT
    )

    (base,) = admission.proposal.base_results
    assert base.result_ref == str(revision)
    assert base.assertion_graph == knowledge.iris.extraction(revision).value
    assert base.entity_root == str(facts.source)
    assert {quad.graph for quad in admission.proposal.additions} == {
        knowledge.iris.extraction(revision)
    }
