"""The private provenance download is a code projection of saved audit facts."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest
import yaml
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF

from src.datamodel_workflow.content_hash import json_sha256, utf8_sha256
from src.datamodel_workflow.generation.context import ValidationReport
from src.datamodel_workflow.generation.modelling import prepare_modelling
from src.datamodel_workflow.generation.modelling_output import DurableStage, ModellingOutput
from src.datamodel_workflow.generation.saved_artifacts import SelectedSavedArtifact
from src.datamodel_workflow.generation.stages.assessments import SavedArtifactOrigin
from src.datamodel_workflow.generation.stages.modelling import CQProposal, ProposedQuestion
from src.datamodel_workflow.threads.modelling_drafts import SavedModellingDraft
from src.datamodel_workflow.threads.modelling_drafts import verified_saved_output
from src.datamodel_workflow.threads.prepared import prepared_evidence_documents
from src.datamodel_workflow.threads.provenance import DraftProvenance, _iri, draft_provenance_input
from tests.support.modelling import SOURCE, cq_only_recipe, modelling_inputs, source_document
from tests.support.modelling_actions import saved_model_draft

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def _history() -> DraftProvenance:
    prepared = prepare_modelling(modelling_inputs(), prompt_yaml=cq_only_recipe(), source=SOURCE)
    proposal = CQProposal(questions=(ProposedQuestion(
        id="who", question="Who petitioned?", rationale="Check the named petitioner.",
    ),))
    failed = DurableStage(
        stage_id="questions", source_id=None, proposal_kind="cq", proposal=proposal,
        report=ValidationReport(valid=False), transcript=(), usage_by_call=(), rounds=(),
        candidate=None,
    )
    output = ModellingOutput(
        kind="cqs", status="needs_review", input_sha256=prepared.input_sha256,
        prompt_sha256=prepared.prompt_sha256, report=ValidationReport(valid=False),
        stages=(failed,), assistant_messages=(),
    )
    at = datetime(2026, 9, 29, 10, tzinfo=UTC)
    attempt = {"thread_id": "thread-1", "item_id": "attempt-1", "type": "attempt",
               "body": {"prepared": prepared.model_dump(mode="json")}, "created_at": at}
    draft = {"thread_id": "thread-1", "item_id": "draft-1", "type": "draft",
             "body": {"attempt_id": "attempt-1", "revision": 1,
                      "content": output.model_dump(mode="json")}, "created_at": at}
    thread = {"_id": "thread-1", "project_id": "rg", "owner_id": "alice",
              "task": "datamodel", "branch": "proposal"}
    saved = SavedModellingDraft(thread, draft, attempt, prepared, output)
    return DraftProvenance((saved,), (), (), (), ())


def test_failed_saved_stage_has_origin_without_invented_checkpoint_or_private_text() -> None:
    history = _history()
    first = draft_provenance_input(history)
    second = draft_provenance_input(history)
    assert first.content == second.content and first.sha256 == second.sha256
    assert b"Alice petitioned" not in first.content
    assert history.drafts[0].prepared.prompt_yaml.encode() not in first.content
    assert b"transcript" not in first.content
    assert b"checkpoint" not in first.content
    parsed = Graph().parse(data=first.content, format="nt")
    entities = set(parsed.subjects(RDF.type, PROV.Entity))
    activities = set(parsed.subjects(RDF.type, PROV.Activity))
    assert entities and activities and not entities.intersection(activities)
    assert len([node for node in entities
                if any("questions:" in str(label) for label in parsed.objects(node, DCTERMS.identifier))]) == 1
    stage_entity = next(node for node in entities if any(
        "questions:" in str(label) for label in parsed.objects(node, DCTERMS.identifier)
    ))
    assert (stage_entity, PROV.wasGeneratedBy, None) in parsed
    assert not any("checkpoint" in str(node) for node in entities)
    assert not list(parsed.triples((None, PROV.startedAtTime, None)))
    assert not list(parsed.triples((None, PROV.endedAtTime, None)))
    assert not list(parsed.triples((None, RDF.type, PROV.SoftwareAgent)))
    assert _iri("rg", "entity:draft", ("thread-1", "draft-1")) != _iri(
        "other-project", "entity:draft", ("thread-1", "draft-1"),
    )


def test_saved_stage_sequence_is_checked_before_audit_or_reuse() -> None:
    saved = _history().drafts[0]
    changed = saved.draft["body"]["content"].copy()
    changed["stages"] = [{**changed["stages"][0], "stage_id": "invented"}]
    draft = {**saved.draft, "body": {**saved.draft["body"], "content": changed}}
    with pytest.raises(ValueError, match="stages differ from the frozen recipe"):
        verified_saved_output(saved.attempt, draft, project_id="rg", branch="proposal")
    changed_kind = saved.draft["body"]["content"].copy()
    changed_kind["stages"] = [{**changed_kind["stages"][0], "proposal_kind": "model"}]
    draft = {**saved.draft, "body": {**saved.draft["body"], "content": changed_kind}}
    with pytest.raises(ValueError, match="stages differ from the frozen recipe"):
        verified_saved_output(saved.attempt, draft, project_id="rg", branch="proposal")


def test_declared_selected_cq_cannot_disappear_from_saved_stage_lineage() -> None:
    saved = _history().drafts[0]
    recipe = yaml.safe_load(saved.prepared.prompt_yaml)
    recipe["stages"][0]["inputs"] = {"cqs": "prepared.cqs"}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.cqs}"
    prompt_yaml = yaml.safe_dump(recipe)
    prompt_sha256 = utf8_sha256(prompt_yaml)
    prepared = saved.prepared.model_copy(update={
        "prompt_yaml": prompt_yaml, "prompt_sha256": prompt_sha256,
    })
    output = saved.output.model_copy(update={"prompt_sha256": prompt_sha256})
    attempt = {**saved.attempt, "body": {"prepared": prepared.model_dump(mode="json")}}
    draft = {**saved.draft, "body": {
        **saved.draft["body"], "content": output.model_dump(mode="json"),
    }}
    malformed = replace(saved, attempt=attempt, draft=draft, prepared=prepared, output=output)
    verified_saved_output(attempt, draft, project_id="rg", branch="proposal")
    with pytest.raises(ValueError, match="lacks its selected CQ input"):
        draft_provenance_input(DraftProvenance((malformed,), (), (), (), ()))


def test_review_receipt_uses_saved_actor_and_exact_draft_without_call_text() -> None:
    history = _history()
    saved = history.drafts[0]
    body = {"draft_item_id": "draft-1", "draft_revision": 1,
            "decision": "changes_requested", "reviewer_id": "alice",
            "input_sha256": saved.prepared.input_sha256,
            "prompt_sha256": saved.prepared.prompt_sha256,
            "output_sha256": json_sha256(saved.draft["body"]["content"])}
    review = {"thread_id": "thread-1", "item_id": "review-1", "type": "cq_review",
              "body": body, "created_at": saved.draft["created_at"]}
    graph = draft_provenance_input(DraftProvenance(
        history.drafts, (), (review,), (), (),
    )).content.decode("utf-8")
    assert "changes_requested" in graph
    assert "Alice petitioned" not in graph


def test_reused_artifact_keeps_origin_and_transitive_source_evidence() -> None:
    saved = _history().drafts[0]
    proposal = saved.output.stages[0].proposal
    reference = source_document("s2", "Earlier source evidence.").document
    selected = SelectedSavedArtifact(
        alias="earlier_questions", kind="cqs", proposal=proposal,
        origin=SavedArtifactOrigin(
            thread_id="prior-thread", attempt_id="prior-attempt", item_id="prior-draft",
            stage_id="questions", sha256=json_sha256(proposal.model_dump(mode="json")),
            created_at="2026-09-28T10:00:00Z", draft_revision=1,
        ), evidence_documents=(reference,),
    )
    recipe = yaml.safe_load(saved.prepared.prompt_yaml)
    recipe["external_inputs"] = {selected.alias: "cqs"}
    recipe["stages"][0]["inputs"] = {"cqs": f"external.{selected.alias}"}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.cqs}"
    prepared = prepare_modelling(
        saved.prepared.inputs.model_copy(update={"selected_artifacts": (selected,)}),
        prompt_yaml=yaml.safe_dump(recipe), source=SOURCE,
    )
    output = saved.output.model_copy(update={"input_sha256": prepared.input_sha256,
                                           "prompt_sha256": prepared.prompt_sha256})
    saved = replace(saved, prepared=prepared, output=output)
    assert reference in prepared_evidence_documents(prepared)
    result = draft_provenance_input(DraftProvenance((saved,), (), (), (), ()))
    graph = Graph().parse(data=result.content, format="nt")
    reused = next(graph.subjects(DCTERMS.identifier, Literal(
        f"prior-thread/prior-draft/questions#{selected.origin.sha256}",
    )))
    attempt = _iri("rg", "activity:attempt", ("thread-1", "attempt-1"))
    assert (attempt, PROV.used, reused) in graph
    assert (reused, PROV.wasGeneratedBy, attempt) not in graph
    assert len(list(graph.subjects(PROV.used, reused))) == 2
    source = _iri("rg", "entity:document", reference.model_dump(mode="json"))
    assert (reused, PROV.wasDerivedFrom, source) in graph
    record = _iri(
        "rg", "entity:saved-record", ("prior-thread", "prior-draft", 1),
    )
    assert graph.value(record, PROV.generatedAtTime).toPython() == datetime(
        2026, 9, 28, 10, tzinfo=UTC,
    )
    assert b"Earlier source evidence." not in result.content
    assert b"earlier_questions" not in result.content


@pytest.mark.integration
@pytest.mark.asyncio
async def test_owner_download_historical_source_exclusion_and_human_revision(model_http) -> None:
    client, service, database, state = model_http
    current, _ = await saved_model_draft(client, service, state, "provenance-model")
    original_id = current["current_draft"]["item_id"]
    original_path = f"/api/threads/provenance-model/drafts/{original_id}/provenance?revision=1"
    first = await client.get(original_path)
    assert first.status_code == 200, first.text
    assert first.json()["format"] == "nt"
    assert (await client.get(original_path)).json() == first.json()
    assert (await client.get(original_path, headers={"x-test-owner": "bob"})).status_code == 404
    original_graph = Graph().parse(data=first.json()["content"], format="nt")
    named = {str(label).split(":", 1)[0]: entity
             for entity in original_graph.subjects(RDF.type, PROV.Entity)
             for label in original_graph.objects(entity, DCTERMS.identifier)
             if str(label).startswith(("plan:", "turtle:"))}
    assert {"plan", "turtle"} <= set(named)
    model_activity = next(original_graph.objects(named["turtle"], PROV.wasGeneratedBy))
    assert (model_activity, PROV.used, named["plan"]) in original_graph
    assert len(set(original_graph.subjects(RDF.type, PROV.SoftwareAgent))) == 1
    assert not any("https://example.org/own#" in str(term)
                   for triple in original_graph for term in triple)

    state["excluded_sources"] = {state["sources"]["s1"].document}
    assert (await client.get(original_path)).json() == first.json()
    original = await database.thread_items.find_one({
        "thread_id": "provenance-model", "item_id": original_id,
    })
    assert original is not None
    original_model = original["body"]["content"]["stages"][-1]["proposal"]
    changed_tbox = original_model["tbox"] + (
        '\n<https://example.org/own#Petition> '
        '<http://www.w3.org/2000/01/rdf-schema#comment> "human correction" .\n'
    )
    correction = {"expected_revision": current["revision"], "draft_item_id": original_id,
                  "draft_revision": 1, "tbox": changed_tbox,
                  "abox": original_model["abox"], "shapes": original_model["shapes"]}
    assert (await client.put("/api/threads/provenance-model/model-draft",
                             json=correction)).status_code == 403
    state["excluded_sources"] = set()
    revised = await client.put("/api/threads/provenance-model/model-draft", json=correction)
    assert revised.status_code == 200, revised.text
    revised_id = revised.json()["current_draft"]["item_id"]
    revised_path = f"/api/threads/provenance-model/drafts/{revised_id}/provenance?revision=2"
    response = await client.get(revised_path)
    assert response.status_code == 200, response.text
    graph = Graph().parse(data=response.json()["content"], format="nt")
    revisions = {str(label).split("#")[1].split(":")[0]: entity
                 for entity in graph.subjects(RDF.type, PROV.Entity)
                 for label in graph.objects(entity, DCTERMS.identifier)
                 if str(label).startswith("provenance-model/")}
    assert (revisions["2"], PROV.wasRevisionOf, revisions["1"]) in graph
    edit_activity = next(graph.objects(revisions["2"], PROV.wasGeneratedBy))
    assert (edit_activity, RDF.type, PROV.Activity) in graph
    assert (edit_activity, PROV.wasAssociatedWith, None) in graph
    assert len(set(graph.subjects(RDF.type, PROV.SoftwareAgent))) == 1
    content = response.json()["content"]
    assert "human correction" not in content
    assert "Alice petitioned" not in content
    await database.thread_items.update_one(
        {"thread_id": "provenance-model", "item_id": revised_id},
        {"$set": {"body.human_model_edit.parent_output_sha256": "0" * 64}},
    )
    assert (await client.get(revised_path)).status_code == 422
