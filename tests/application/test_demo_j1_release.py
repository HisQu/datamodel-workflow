"""J1 through canonical HTTP, real local Git and the ordinary isolated worker."""

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF
import yaml

from datamodel_workflow.core.content_hash import canonical_json
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    proposal_revision,
)
from tests.support.demo_http import demo_http
from tests.support.mongo import disposable_mongo as disposable_mongo

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
SELECTION = {"provider": "test", "model": "test"}


async def request(demo, method, path, *, expected=200, **kwargs):
    response = await demo.client.request(method, path, **kwargs)
    assert response.status_code == expected, f"{method} {path}: {response.text}"
    return response.json()


async def import_document(demo, identity, text):
    staged = await request(
        demo,
        "POST",
        "/api/corpus/imports/upload",
        expected=201,
        files={"file": (identity + ".txt", text.encode(), "text/plain")},
        data={
            "operation_id": "j1-import-" + identity,
            "recipe": f'{{"version":1,"format":"text","document_id":"{identity}"}}',
        },
    )
    await request(
        demo,
        "POST",
        f"/api/corpus/imports/{staged['import_id']}/activate",
        json={"expected_preview_sha256": staged["preview_sha256"]},
    )
    return await request(
        demo,
        "GET",
        "/api/corpus/documents",
        params={"corpus_id": "fictional-demo", "document_id": identity},
    )


async def start(
    demo,
    identity,
    document,
    recipe,
    *,
    inputs=None,
    source=None,
    automatic=False,
    existing=False,
):
    thread = (
        await request(demo, "GET", f"/api/runs/{identity}")
        if existing
        else await request(
            demo,
            "POST",
            "/api/threads",
            json={
                "thread_id": identity,
                "recipe_id": recipe,
                "document_ids": [document],
                "intent": "Record the fictional person's exact name",
                **({"recipe_source": source} if source else {}),
            },
        )
    )
    body = {
        "thread_id": identity,
        "expected_revision": thread["revision"],
        "recipe_id": recipe,
        "selection": SELECTION,
        "context_choice": {"example_count": 0},
        "automation": {"automatic_acceptance": automatic},
        "input_references": inputs or {},
        **({"recipe_source": source} if source else {}),
    }
    preview = await request(demo, "POST", "/api/runs/preview", json=body)
    before = await request(demo, "GET", f"/api/runs/{identity}")
    assert before["status"] == "draft"
    body["expected_prepared_sha256"] = preview["input_sha256"]
    queued = await request(demo, "POST", "/api/runs", expected=202, json=body)
    assert queued["status"] == "queued"
    recording = await request(demo, "GET", f"/api/runs/{identity}/recording")
    assert recording["prepared"]["input_sha256"] == preview["input_sha256"]
    assert recording["checkpoints"] == []
    return recording["prepared"]


async def human(demo, identity, payload, reason):
    current = await request(demo, "GET", f"/api/runs/{identity}")
    assert current["status"] == "paused"
    await request(
        demo,
        "POST",
        f"/api/runs/{identity}/human-input",
        expected=202,
        json={
            "expected_revision": current["revision"],
            "input": {
                "step_id": current["pending_step_id"],
                "actor_id": current["owner_id"],
                "reason": reason,
                "payload": payload,
            },
        },
    )
    await demo.worker()


def checkpoint(recording, step):
    return next(item for item in recording["checkpoints"] if item["step_id"] == step)


def selector(item):
    origin = item["result"]["reference"]["origin"]
    return {
        "draft_item_id": origin["item_id"],
        "draft_revision": origin["draft_revision"],
    }


async def test_j1_publication_pilots_release_batch_and_send_to_design(
    disposable_mongo, tmp_path, monkeypatch
):
    async with demo_http(disposable_mongo, tmp_path, monkeypatch) as demo:
        documents = {}
        for identity, name in (
            ("alice", "Alice"),
            ("bruno", "Bruno"),
            ("clara", "Clara"),
            ("dora", "Dora"),
            ("invalid-extraction", "Erika"),
        ):
            documents[identity] = await import_document(
                demo, identity, f"{name} is a person."
            )

        # Publication starts with a real checked model and recorded owner decisions.
        await start(demo, "j1-model", "alice", "ner_opa")
        await demo.worker()
        modelling = await request(demo, "GET", "/api/runs/j1-model/recording")
        model = checkpoint(modelling, "turtle")
        assert model["report"]["valid"]
        assert model["check_evidence"]["dataset_report"]["shacl"]["status"] == "passed"
        await human(
            demo,
            "j1-model",
            {"decision": "accept"},
            "Reviewed Alice against her exact source",
        )
        await human(
            demo,
            "j1-model",
            {"operation_id": "j1-model-accept"},
            "Accept the reviewed model example",
        )
        readiness = await request(
            demo, "GET", "/api/threads/j1-model/publication/readiness"
        )
        assert readiness["blockers"] == []
        assert readiness["questions"]
        publication_body = {
            "expected_revision": readiness["expected_revision"],
            **selector(model),
            "expected_head_sha": readiness["expected_head_sha"],
            "shapes_review_revision": "j1-shapes-scientific-review-1",
            "reviewed_cqs": [
                {
                    "question_id": question["question_id"],
                    "reviewed_revision": "j1-cq-scientific-review-1",
                    "ask": True,
                }
                for question in readiness["questions"]
            ],
        }
        publication = await request(
            demo,
            "POST",
            "/api/threads/j1-model/publication/prepare",
            json=publication_body,
        )
        assert not publication["report"]["blocking"]
        assert {"fictional.ttl", "shapes.ttl", "cqs.json"} <= set(
            publication["owned_source_review"]
        )
        receipt = await request(
            demo,
            "POST",
            "/api/threads/j1-model/publish",
            json={
                "expected_revision": readiness["expected_revision"],
                **selector(model),
                "expected_head_sha": readiness["expected_head_sha"],
                "acknowledgement_sha256": publication["acknowledgement_sha256"],
                "operation_id": "j1-publish",
                "version": "1.0.0",
            },
        )
        assert receipt["candidate_sha256"] == publication["candidate_sha256"]
        assert receipt["commit_sha"] != readiness["expected_head_sha"]
        candidate = await request(
            demo,
            "POST",
            "/api/threads/extraction-releases/prepare",
            json={"publication_operation_id": "j1-publish", "branch": "main"},
        )
        assert (
            candidate["authority"] == "draft"
            and candidate["release_authorized"] is False
        )
        assert candidate["publication"]["commit_sha"] == receipt["commit_sha"]
        assert (
            candidate["publication"]["receipt"]["commit_sha"] == receipt["commit_sha"]
        )
        assert candidate["publication"]["tag"] == receipt["tag"]
        assert candidate["has_shapes"] and all(
            q["status"] == "reviewed" for q in candidate["cqs"]
        )
        candidate_ref = candidate["result_reference"]
        assert candidate_ref["kind"] == "candidate"

        # The personal recipe changes only the human tail; every producing step stays exact.
        pilot_recipe = yaml.safe_load(candidate["recipe_content"])
        pilot_recipe["id"] = "j1_pilot"
        acceptance = pilot_recipe["steps"].pop()
        assert acceptance["kind"] == "accept"
        pilot_recipe["steps"].append(
            {"id": "review", "kind": "review", "inputs": {"target": "extract"}}
        )
        acceptance["inputs"]["review"] = "review"
        pilot_recipe["steps"].append(acceptance)
        saved = await request(
            demo,
            "PUT",
            "/api/pipelines/personal/j1_pilot",
            params={"repository": "HisQu/fictional-demo"},
            json={
                "content": yaml.safe_dump(pilot_recipe, sort_keys=False),
                "expected_blob_sha": None,
            },
        )
        pilot_refs = []
        for document in ("alice", "bruno"):
            identity = "j1-pilot-" + document
            prepared = await start(
                demo,
                identity,
                document,
                "j1_pilot",
                inputs={"external.model": candidate_ref},
                source=saved["source"],
            )
            assert (
                prepared["bound_inputs"]["external.model"]["reference"] == candidate_ref
            )
            assert (
                prepared["documents"][0]["document"]
                == documents[document]["source"]["current"]
            )
            await demo.worker()
            await human(
                demo,
                identity,
                {"decision": "accept"},
                f"Reviewed the grounded {document} pilot",
            )
            recorded = await request(demo, "GET", f"/api/runs/{identity}/recording")
            extraction = checkpoint(recorded, "extract")
            assert (
                extraction["report"]["valid"]
                and checkpoint(recorded, "verify")["report"]["valid"]
            )
            assert (
                checkpoint(recorded, "review")["result"]["payload"]["target"]
                == extraction["result"]["reference"]
            )
            assert (await request(demo, "GET", f"/api/runs/{identity}"))[
                "pending_step_id"
            ] == "accept"
            assert (
                extraction["check_evidence"]["dataset_report"]["shacl"]["status"]
                == "passed"
            )
            pilot_refs.append(extraction["result"]["reference"])
        await request(
            demo,
            "POST",
            "/api/threads/extraction-releases/pilots",
            expected=201,
            json={
                "thread_id": "j1-pilot-alice",
                "pilot_id": "j1-pilot",
                "candidate_sha256": candidate["candidate_sha256"],
                "results": pilot_refs,
            },
        )
        actor = (await request(demo, "GET", "/api/runs/j1-model"))["owner_id"]
        release = await request(
            demo,
            "POST",
            "/api/threads/extraction-releases/approve",
            expected=201,
            json={
                "publication_operation_id": "j1-publish",
                "branch": "main",
                "operation_id": "j1-release",
                "pilot_thread_id": "j1-pilot-alice",
                "pilot_id": "j1-pilot",
                "candidate_sha256": candidate["candidate_sha256"],
                "policy_sha256": candidate["policy_sha256"],
                "mapping_sha256": candidate["mapping_sha256"],
                "review": {
                    "decision": "approved",
                    "reviewer_id": actor,
                    "rationale": "Both fictional pilots are grounded and technically valid",
                    "review_revision": "j1-release-scientific-review-1",
                },
            },
        )
        release_sha = release["release"]["release_sha256"]
        released = await request(
            demo, "GET", f"/api/threads/extraction-releases/{release_sha}"
        )
        assert released["result_reference"] == release["result_reference"]
        assert (
            released["authority"] == "released"
            and released["release_authorized"] is True
        )
        released_result = await request(
            demo,
            "POST",
            "/api/results/read",
            json={"reference": released["result_reference"]},
        )
        members = released_result["payload"]["pilot_members"]
        assert [item["output_sha256"] for item in members] == [
            ref["sha256"] for ref in pilot_refs
        ]
        assert [item["source"] for item in members] == [
            documents[key]["source"]["current"] for key in ("alice", "bruno")
        ]
        assert all(item["review_item_id"].endswith(":review") for item in members)

        # Released application goes through exactly the same run loop and acceptance policy.
        await start(
            demo,
            "j1-single",
            "clara",
            "extraction",
            inputs={"external.model": released["result_reference"]},
            automatic=True,
        )
        await demo.worker()
        historical = await request(demo, "GET", "/api/runs/j1-single/recording")
        assert (
            checkpoint(historical, "accept")["result"]["payload"]["target"]
            == checkpoint(historical, "extract")["result"]["reference"]
        )
        assert (await request(demo, "GET", "/api/runs/j1-single"))[
            "terminal_outcome"
        ] == "accepted"
        single_document = await request(
            demo,
            "GET",
            "/api/corpus/documents",
            params={"corpus_id": "fictional-demo", "document_id": "clara"},
        )
        assert (
            single_document["results"]["items"][0]["result"]["reference"]
            == checkpoint(historical, "extract")["result"]["reference"]
        )
        batch_body = {
            "branch": "main",
            "recipe_id": "extraction",
            "document_ids": ["dora", "invalid-extraction"],
            "intent": "Apply the reviewed fictional release",
            "selection": SELECTION,
            "context_choice": {"example_count": 0},
            "automation": {"automatic_acceptance": True},
            "candidate_sha256": candidate["candidate_sha256"],
            "release_sha256": release_sha,
        }
        preview = await request(demo, "POST", "/api/batches/preview", json=batch_body)
        batch = await request(
            demo,
            "POST",
            "/api/batches",
            expected=202,
            json={
                **batch_body,
                "batch_id": "j1-batch",
                "expected_prepared_sha256": preview["prepared_input_sha256"],
            },
        )
        await demo.worker()
        batch = await request(demo, "GET", "/api/batches/j1-batch")
        assert batch == await request(demo, "GET", "/api/thread-batches/j1-batch")
        assert (batch["total"], batch["finished"]) == (2, 2)
        by_document = {item["document_id"]: item for item in batch["items"]}
        assert by_document["dora"]["status"] == "accepted"
        assert by_document["invalid-extraction"]["status"] != "accepted"
        exception_id = by_document["invalid-extraction"]["thread_id"]
        exception = await request(demo, "GET", f"/api/runs/{exception_id}/recording")
        failed = checkpoint(exception, "extract")
        assert not failed["report"]["valid"] and failed["report"]["issues"]
        assert not any(item["step_id"] == "accept" for item in exception["checkpoints"])
        reason = (
            "The quoted fictional source does not support the extra asserted relation"
        )
        current = await request(demo, "GET", f"/api/runs/{exception_id}")
        child = await request(
            demo,
            "POST",
            f"/api/threads/{exception_id}/send-to-design",
            json={
                "expected_revision": current["revision"],
                **selector(failed),
                "reason": reason,
                "new_thread_id": "j1-back-to-design",
                "recipe_id": "ner_opa",
            },
        )
        assert child["intent_preview"] == reason
        assert child["documents"] == [
            documents["invalid-extraction"]["source"]["current"]
        ]
        child_events = await request(
            demo, "GET", "/api/threads/j1-back-to-design/events"
        )
        linked = next(
            item["body"]["event"]
            for item in child_events["items"]
            if item["type"] == "recorded_event"
            and item["body"]["event"]["type"] == "sent_to_design"
        )
        assert (
            linked["result"] == failed["result"]["reference"]
            and linked["reason"] == reason
        )
        child_prepared = await start(
            demo,
            child["_id"],
            "invalid-extraction",
            "ner_opa",
            existing=True,
        )
        assert child_prepared["documents"][0]["document"] == child["documents"][0]
        assert all(
            step["context"]["instruction"]["intent"] == reason
            for step in child_prepared["steps"]
            if "instruction" in step["context"]
        )
        await demo.worker()
        child_recording = await request(
            demo, "GET", f"/api/runs/{child['_id']}/recording"
        )
        child_model = checkpoint(child_recording, "turtle")
        assert all(item["report"]["valid"] for item in child_recording["checkpoints"])
        assert "unsupported" not in child_model["result"]["payload"]["abox"]
        assert child_model["result"]["reference"] != failed["result"]["reference"]
        await human(
            demo,
            child["_id"],
            {"decision": "accept"},
            "Reviewed the source-grounded design response and its exact model",
        )
        await human(
            demo,
            child["_id"],
            {"operation_id": "j1-design-response-accept"},
            "Accept the checked design response without changing earlier work",
        )
        completed_child = await request(
            demo, "GET", f"/api/runs/{child['_id']}/recording"
        )
        assert (
            checkpoint(completed_child, "review")["result"]["payload"]["target"]
            == child_model["result"]["reference"]
        )
        assert (
            checkpoint(completed_child, "accept")["result"]["payload"]["target"]
            == child_model["result"]["reference"]
        )
        assert await request(demo, "GET", "/api/runs/j1-single/recording") == historical
        assert (
            await request(demo, "GET", f"/api/runs/{exception_id}/recording")
            == exception
        )
        assert (
            await request(
                demo, "GET", f"/api/threads/extraction-releases/{release_sha}"
            )
            == released
        )
        provenance = await request(
            demo,
            "GET",
            f"/api/threads/j1-single/drafts/{selector(checkpoint(historical, 'extract'))['draft_item_id']}/provenance",
            params={
                "revision": selector(checkpoint(historical, "extract"))[
                    "draft_revision"
                ]
            },
        )
        graph = Graph().parse(data=provenance["content"], format="nt")
        release_entities = tuple(
            graph.subjects(
                DCTERMS.description,
                Literal(canonical_json(released["result_reference"])),
            )
        )
        extraction_entities = tuple(
            graph.subjects(
                DCTERMS.description,
                Literal(
                    canonical_json(
                        checkpoint(historical, "extract")["result"]["reference"]
                    )
                ),
            )
        )
        assert len(release_entities) == len(extraction_entities) == 1
        assert (
            extraction_entities[0],
            PROV.wasDerivedFrom,
            release_entities[0],
        ) in graph
        assert tuple(graph.subjects(PROV.used, release_entities[0]))


async def test_authored_model_repair_reuses_exact_frozen_checker(
    disposable_mongo, tmp_path, monkeypatch
):
    async with demo_http(disposable_mongo, tmp_path, monkeypatch) as demo:
        document = await import_document(demo, "invalid-model", "Frida is a person.")
        await authored_model_repair(demo, document)


async def authored_model_repair(demo, document):
    """A person restores one authored fixture baseline; no oracle approves arbitrary edits."""
    await start(demo, "j1-failed-model", "invalid-model", "ner_opa")
    await demo.worker()
    failed_recording = await request(demo, "GET", "/api/runs/j1-failed-model/recording")
    failed = checkpoint(failed_recording, "turtle")
    assert not failed["report"]["valid"]
    assert all(
        checkpoint(failed_recording, step)["report"]["valid"]
        for step in ("annotate", "plan")
    )
    before = failed["result"]
    unsupported = (
        f"<{before['payload']['evidence'][0]['subject_iri']}> "
        '<https://example.test/fictional/unsupported> "Unsupported assertion" .'
    )
    assert unsupported in before["payload"]["abox"]
    authored = {
        **before["payload"],
        "abox": before["payload"]["abox"].replace(unsupported, ""),
    }
    restored_revision = proposal_revision(
        PlanProposal.model_validate_json(
            canonical_json(checkpoint(failed_recording, "plan")["result"]["payload"])
        ),
        ModelProposal.model_validate_json(canonical_json(authored)),
    )
    original_context = next(
        step["context"]["ontology"]
        for step in failed_recording["prepared"]["steps"]
        if step["id"] == "turtle"
    )
    assert (
        f"proposal:{restored_revision}:name"
        in original_context["base"]["current_sample_expectations"]
    )
    saved = await request(
        demo,
        "PUT",
        "/api/pipelines/personal/j1_edit_result",
        params={"repository": "HisQu/fictional-demo"},
        json={
            "expected_blob_sha": None,
            "content": yaml.safe_dump(
                {
                    "schema_version": 3,
                    "id": "j1_edit_result",
                    "external_inputs": {"result": "model"},
                    "steps": [
                        {
                            "id": "edit",
                            "kind": "edit",
                            "inputs": {"target": "external.result"},
                        },
                        {
                            "id": "review",
                            "kind": "review",
                            "inputs": {"target": "edit"},
                        },
                        {
                            "id": "accept",
                            "kind": "accept",
                            "inputs": {"target": "edit", "review": "review"},
                        },
                    ],
                },
                sort_keys=False,
            ),
        },
    )
    for identity, payload, valid in (
        (
            "j1-arbitrary-edit",
            {**authored, "summary": "Another unreviewed candidate revision"},
            False,
        ),
        ("j1-model-repair", authored, True),
    ):
        prepared = await start(
            demo,
            identity,
            "invalid-model",
            "j1_edit_result",
            inputs={"external.result": before["reference"]},
            source=saved["source"],
        )
        assert (
            prepared["bound_inputs"]["external.result"]["reference"]
            == before["reference"]
        )
        assert prepared["documents"][0]["document"] == document["source"]["current"]
        await demo.worker()
        await human(
            demo,
            identity,
            payload,
            "Remove the unsupported fictional relation while retaining the exact source-supported model",
        )
        edited_recording = await request(demo, "GET", f"/api/runs/{identity}/recording")
        edited = checkpoint(edited_recording, "edit")
        assert edited["report"]["valid"] is valid, edited["report"]
        assert edited["actor_mode"] == "person"
        assert edited["result"]["reference"]["kind"] == "model"
        assert edited["result"]["reference"] != before["reference"]
        assert edited["calls_used"] == 0 and edited["transcript"] == []
        assert edited["check_evidence"]["dataset_report"] is not None
        if not valid:
            assert any(
                "current-sample outcome is not applicable" in issue["message"]
                for issue in edited["report"]["issues"]
            )
            assert (await request(demo, "GET", f"/api/runs/{identity}"))[
                "status"
            ] == "invalid"
            continue
        assert edited["check_evidence"]["dataset_report"]["shacl"]["status"] == "passed"
        assert all(
            cq["comparison"]["status"] == "passed"
            for cq in edited["check_evidence"]["dataset_report"]["cqs"]
        )
        await human(
            demo,
            identity,
            {"decision": "accept"},
            "Reviewed this exact authored repair against the fictional source",
        )
        await human(
            demo,
            identity,
            {"operation_id": "j1-authored-model-accept"},
            "Accept the checked and explicitly reviewed repair",
        )
        accepted_recording = await request(
            demo, "GET", f"/api/runs/{identity}/recording"
        )
        assert (
            checkpoint(accepted_recording, "accept")["result"]["payload"]["target"]
            == edited["result"]["reference"]
        )
        provenance = await request(
            demo,
            "GET",
            f"/api/threads/{identity}/drafts/{selector(edited)['draft_item_id']}/provenance",
            params={"revision": selector(edited)["draft_revision"]},
        )
        graph = Graph().parse(data=provenance["content"], format="nt")
        output = next(
            graph.subjects(
                DCTERMS.description,
                Literal(canonical_json(edited["result"]["reference"])),
            )
        )
        ancestor = next(
            graph.subjects(
                DCTERMS.description, Literal(canonical_json(before["reference"]))
            )
        )
        assert (output, PROV.wasDerivedFrom, ancestor) in graph
        assert any(
            (actor, RDF.type, PROV.Person) in graph
            for action in graph.objects(output, PROV.wasGeneratedBy)
            for actor in graph.objects(action, PROV.wasAssociatedWith)
        )
    assert (
        await request(demo, "GET", "/api/runs/j1-failed-model/recording")
        == failed_recording
    )
