"""Immutable proposals, classification, idempotency and recoverable delivery."""

from __future__ import annotations

import asyncio
import uuid
from typing import TYPE_CHECKING

import pytest

from dmw.data import DatasetId
from dmw.data.knowledge.companion_admissions import AdmissionState
from dmw.data.knowledge.companion_admissions.models import (
    CompanionProposal,
    CompanionProposalId,
    payload_digest,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, ThreadId
from dmw.kernel.json_forms import jcs_digest
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.companion_admissions.support import (
    EDITOR,
    EX,
    TARGET,
    capture,
    instance_facts,
    published,
    replace_value,
)

if TYPE_CHECKING:
    from dmw.data import KnowledgeData
    from dmw.data.knowledge.companion_admissions import Admission, CompanionCapture

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _marker(knowledge: KnowledgeData, dataset_id: str, version: int) -> str:
    return knowledge.iris.dataset_version(DatasetId.parse(dataset_id), version).value


def _entity(knowledge: KnowledgeData) -> str:
    facts = instance_facts()
    return knowledge.iris.extracted_entity(facts.source.thread_id, facts.output_entry, "ada").value


async def _admit(
    knowledge: KnowledgeData, edit: CompanionCapture, *, target: str = TARGET
) -> Admission:
    return await knowledge.connected_apps.admit(
        edit, app_id="fictional-rs", target_id=target, actor_user_id=EDITOR, now=fictional.AT
    )


async def test_literal_correction_has_explicit_quads_recorded_entities_and_evidence(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    entity = _entity(knowledge)
    edit = capture(
        marker, replace_value(marker, entity, RDFS["label"].value, '"Ada"@en', '"Adela"@en')
    )
    result = await _admit(knowledge, edit)
    proposal = result.proposal
    graph = knowledge.iris.extraction(instance_facts().source)
    assert result.state is AdmissionState.RECORDED
    assert proposal.route == "instance_correction"
    assert proposal.additions == (
        Quad(Iri(entity), RDFS["label"], Literal("Adela", language="en"), graph),
    )
    assert proposal.deletions == (
        Quad(Iri(entity), RDFS["label"], Literal("Ada", language="en"), graph),
    )
    corrected = proposal.corrected_statements
    assert corrected is not None
    assert corrected.document == fictional.DOCUMENT
    assert corrected.model == fictional.CONTENT_VERSION
    assert corrected.statements[1].triples == (
        f'<urn:dmw:entity:ada> <{RDFS["label"].value}> "Adela"@en .',
    )
    assert corrected.statements[1].evidence == instance_facts().instance_data.statements[1].evidence  # type: ignore[union-attr]
    assert corrected.statements[1].note == "name evidence"
    assert proposal.base_results[0].digest == version.release.members[0].assertion_digest
    assert proposal.human_binding.user_id == str(EDITOR)
    assert proposal.payload_digest == jcs_digest(edit.model_dump(mode="json", by_alias=True))
    assert proposal.delegation_ref == edit.capture_id
    assert CompanionProposal.model_validate_json(proposal.model_dump_json()) == proposal
    assert await knowledge.connected_apps.admission("fictional-rs", edit.capture_id) == result


async def test_pure_deletion_drops_the_empty_statement(knowledge: KnowledgeData) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    edit = capture(
        marker,
        f"DELETE DATA {{ GRAPH <{marker}> {{ "
        f'<{_entity(knowledge)}> <{RDFS["label"].value}> "Ada"@en . }} }}',
    )
    proposal = (await _admit(knowledge, edit)).proposal
    assert not proposal.additions
    assert len(proposal.deletions) == 1
    assert proposal.corrected_statements is not None
    assert [statement.note for statement in proposal.corrected_statements.statements] == [
        "type",
        "role evidence",
    ]


async def test_three_a_b_a_captures_are_three_proposals_and_do_not_change_persistent_data(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    before = await knowledge.datasets.export_package(version)
    graph = knowledge.iris.extraction(instance_facts().source)
    query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o } ORDER BY ?s ?p ?o"
    stored_before = await knowledge.store.select(query, graphs=[graph], maximum_solutions=1000)
    proposals = []
    for name in ("A", "B", "A"):  # Independent browser saves must run in order.
        proposals.append(  # noqa: PERF401 - these are sequential captures
            (
                await _admit(
                    knowledge,
                    capture(
                        marker,
                        replace_value(
                            marker,
                            _entity(knowledge),
                            RDFS["label"].value,
                            '"Ada"@en',
                            f'"{name}"@en',
                        ),
                    ),
                )
            ).proposal
        )
    assert len({proposal.proposal_id for proposal in proposals}) == 3
    assert proposals[0].additions == proposals[2].additions
    assert before == await knowledge.datasets.export_package(version)
    assert stored_before == await knowledge.store.select(
        query, graphs=[graph], maximum_solutions=1000
    )
    assert len(await knowledge.connected_apps.pending_deliveries()) == 3


async def test_retry_and_concurrent_retry_return_one_admission_but_changed_bytes_conflict(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    edit = capture(
        marker, replace_value(marker, _entity(knowledge), RDFS["label"].value, '"Ada"@en', '"A"@en')
    )
    first, second = await asyncio.gather(_admit(knowledge, edit), _admit(knowledge, edit))
    assert first == second == await _admit(knowledge, edit)
    assert len(await knowledge.connected_apps.pending_deliveries()) == 1
    changed = edit.model_copy(update={"page": "https://fictional.invalid/other"})
    assert payload_digest(changed) != payload_digest(edit)
    with pytest.raises(DmwError) as conflict:
        await _admit(knowledge, changed)
    assert conflict.value.code is ErrorCode.CAPTURE_CONFLICT
    assert conflict.value.code.http_status.value == 409


async def test_model_label_routes_to_its_model_graph_and_delivery_machine_is_explicit(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    edit = capture(
        marker,
        replace_value(marker, f"{EX}Person", RDFS["label"].value, '"Person"@en', '"Human"@en'),
    )
    admission = await _admit(knowledge, edit)
    proposal = admission.proposal
    model_graph = knowledge.iris.item_version(VersionRef.parse(fictional.CONTENT_VERSION))
    assert admission.modelling_client_key == f"companion:fictional-rs:{edit.capture_id}"
    assert proposal.route == "modelling"
    assert {quad.graph for quad in (*proposal.additions, *proposal.deletions)} == {model_graph}
    assert proposal.corrected_statements is None
    assert proposal.base_results == ()
    entry = instance_facts().source
    change_set_id = ChangeSetId.generate()
    with pytest.raises(DmwError):
        await knowledge.connected_apps.mark_routed_to_modelling(
            "fictional-rs", edit.capture_id, change_set_id
        )
    opening = await knowledge.connected_apps.mark_modelling_opening(
        "fictional-rs", edit.capture_id, entry
    )
    assert opening.state is AdmissionState.MODELLING_OPENING
    assert opening.modelling_entry_ref == str(entry)
    assert opening.modelling_client_key == admission.modelling_client_key
    assert await knowledge.connected_apps.pending_deliveries() == (opening,)
    with pytest.raises(DmwError):
        await knowledge.connected_apps.mark_modelling_opening(
            "fictional-rs", edit.capture_id, entry
        )
    routed = await knowledge.connected_apps.mark_routed_to_modelling(
        "fictional-rs", edit.capture_id, change_set_id
    )
    assert routed.state is AdmissionState.ROUTED_TO_MODELLING
    assert routed.change_set_id == str(change_set_id)
    assert routed.modelling_entry_ref == str(entry)
    assert (
        await knowledge.connected_apps.mark_routed_to_modelling(
            "fictional-rs", edit.capture_id, change_set_id
        )
        == routed
    )
    assert await knowledge.connected_apps.pending_deliveries() == ()
    with pytest.raises(DmwError) as failed:
        await knowledge.connected_apps.mark_delivered(
            "fictional-rs", edit.capture_id, instance_facts().source
        )
    assert failed.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_model_property_on_instance_is_an_instance_correction_with_inverse_entity_mapping(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    root = instance_facts().source
    town = knowledge.iris.extracted_entity(root.thread_id, root.entry_number, "town").value
    edit = capture(
        marker,
        replace_value(
            marker, _entity(knowledge), f"{EX}livesIn", f"<{town}>", f"<{_entity(knowledge)}>"
        ),
    )
    proposal = (await _admit(knowledge, edit)).proposal
    assert proposal.route == "instance_correction"
    assert proposal.corrected_statements is not None
    assert proposal.corrected_statements.statements[2].triples == (
        f"<urn:dmw:entity:ada> <{EX}livesIn> <urn:dmw:entity:ada> .",
    )


async def test_delivery_failure_recovers_without_replacing_the_envelope(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    edit = capture(
        marker, replace_value(marker, _entity(knowledge), RDFS["label"].value, '"Ada"@en', '"A"@en')
    )
    admission = await _admit(knowledge, edit)
    failed = await knowledge.connected_apps.mark_delivery_failed(
        "fictional-rs", edit.capture_id, "fictional_unavailable"
    )
    assert failed.state is AdmissionState.DELIVERY_FAILED
    assert await knowledge.connected_apps.pending_deliveries() == ()
    await knowledge.connected_apps.recover()
    answer = ThreadEntryRef(thread_id=instance_facts().source.thread_id, entry_number=20)
    delivered = await knowledge.connected_apps.mark_delivered(
        "fictional-rs", edit.capture_id, answer
    )
    assert delivered.state is AdmissionState.DELIVERED
    assert delivered.answer_ref == str(answer)
    assert delivered.proposal == admission.proposal
    assert await _admit(knowledge, edit) == delivered
    assert (
        await knowledge.connected_apps.mark_delivered("fictional-rs", edit.capture_id, answer)
        == delivered
    )
    assert await knowledge.connected_apps.pending_deliveries() == ()
    with pytest.raises(DmwError) as bad:
        await knowledge.connected_apps.mark_routed_to_modelling(
            "fictional-rs", edit.capture_id, ChangeSetId.generate()
        )
    assert bad.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_pending_candidate_records_its_parent_and_exact_assertion_head(
    knowledge: KnowledgeData,
) -> None:
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    first_edit = capture(
        marker,
        replace_value(marker, _entity(knowledge), RDFS["label"].value, '"Ada"@en', '"A"@en'),
    )
    first = await _admit(knowledge, first_edit)
    candidate_facts = instance_facts(entry=20, entity_root=str(instance_facts().source))
    candidate = await knowledge.extractions.record(candidate_facts)
    await knowledge.connected_apps.mark_delivered(
        "fictional-rs", first_edit.capture_id, candidate_facts.source
    )
    second = await _admit(
        knowledge,
        capture(
            marker,
            replace_value(marker, _entity(knowledge), RDFS["label"].value, '"Ada"@en', '"B"@en'),
        ),
    )
    assert second.proposal.parent_proposal_id == first.proposal.proposal_id
    assert second.proposal.expected_candidate_head == candidate.record.digests.assertion


@pytest.mark.parametrize("elsewhere", ["admission", "answer"])
async def test_a_pending_candidate_is_one_of_the_publications_project(
    knowledge: KnowledgeData, elsewhere: str
) -> None:
    # Spec: knowledge-data.md K-9b, "One project".
    version = await published(knowledge)
    marker = _marker(knowledge, version.release.dataset_id, 1)
    edits = [
        capture(
            marker,
            replace_value(marker, _entity(knowledge), RDFS["label"].value, '"Ada"@en', name),
        )
        for name in ('"A"@en', '"B"@en')
    ]
    first = await _admit(knowledge, edits[0])
    candidate = instance_facts(entry=20, entity_root=str(instance_facts().source))
    other_project = str(ProjectId.generate())
    if elsewhere == "answer":
        # A root nobody recorded, so recording takes the other project's answer.
        unrooted = instance_facts(entry=20, entity_root=f"{ThreadId.generate()}#7")
        candidate = unrooted.model_copy(update={"project_id": other_project})
    await knowledge.extractions.record(candidate)
    admitted = {
        "proposal_id": str(CompanionProposalId.generate()),
        "delegation_ref": str(uuid.uuid4()),
        "project_id": other_project if elsewhere == "admission" else first.proposal.project_id,
    }
    await knowledge.records.admissions.insert(
        first.model_copy(
            update={
                "proposal": first.proposal.model_copy(update=admitted),
                "state": AdmissionState.DELIVERED,
                "answer_ref": str(candidate.source),
            }
        )
    )

    second = await _admit(knowledge, edits[1])

    assert (second.proposal.parent_proposal_id, second.proposal.expected_candidate_head) == (
        None,
        None,
    )
