"""The private provenance download is a code projection of saved audit facts."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.connections.usage import UsageReservation

from datamodel_workflow.generation.prompts import (
    bundled_modelling_prompt,
    expanded_stage_messages,
)

from dataclasses import replace
from datetime import UTC, datetime
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest
import yaml
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.connections.usage import ConnectionUsageService
from datamodel_workflow.connections.usage_models import UsageContext
from datamodel_workflow.connections.receipts import ProviderResponseFacts
from gta.completion import CompletionRuntimeFacts, CompletionService, MockAdapter
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    CheckpointPersistence,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import encode_modelling_result
from datamodel_workflow.generation.modelling_output import DurableStage, ModellingOutput
from datamodel_workflow.generation.saved_artifacts import SelectedSavedArtifact
from datamodel_workflow.generation.prompts import parse_prompt_set
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.generation.stages.artifacts import ABoxProposal
from datamodel_workflow.generation.stages.modelling import (
    CQProposal,
    ModelProposal,
    PlanProposal,
    ProposedQuestion,
)
from datamodel_workflow.assertion_provenance import OA
from datamodel_workflow.threads.modelling_drafts import SavedModellingDraft
from datamodel_workflow.threads.modelling_drafts import verified_saved_output
from datamodel_workflow.threads.models import (
    ModellingDraftRef,
    ThreadCreate,
    Attempt,
    ArtifactRevision,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import make_attempt, prepared_run
from datamodel_workflow.threads.records import stored_item, stored_thread
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.provenance import identity_iri as _iri
from datamodel_workflow.threads.prepared import prepared_evidence_documents
from datamodel_workflow.threads.provenance import (
    DraftProvenance,
    draft_provenance_input,
    load_draft_provenance,
)
from tests.support.modelling import (
    EX,
    SOURCE,
    artifact_recipe,
    cq_only_recipe,
    model_response,
    modelling_inputs,
    plan_response,
    source_document,
    cq_response,
)
from tests.support.modelling_actions import saved_model_draft, completion_response
from tests.support.threads import decode_fixture_item, hydrated_item_document
from datamodel_workflow.threads.preparation_storage import (
    FrozenBlobRef,
    StoredModellingPreparation,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def _thread_record(values, documents, at):
    raw, _ = ThreadRepository.initial_documents(
        ThreadCreate(
            thread_id=values["_id"],
            project_id=values["project_id"],
            owner_id=values["owner_id"],
            task=values["task"],
            branch=values["branch"],
            documents=documents,
            initial_message="Recorded provenance fixture intent",
            initial_status="needs_input",
        ),
        at,
    )
    raw.update(values)
    return stored_thread(raw)


def _item_document(values):
    """Restore the test Mongo envelope around the immutable captured payload."""
    body = values["body"]
    if values["type"] == "attempt":
        prepared = body["prepared"]
        inputs = prepared["inputs"]
        control = Attempt(
            attempt_id=values["item_id"],
            intent_item_ids=("fixture-intent",),
            documents=tuple(
                DocumentRef.model_validate(source["document"])
                for source in inputs["evidence"]["sources"]
            ),
            snapshot=DatamodelSnapshotRef.model_validate(inputs["scope"]["snapshot"]),
            prompt=ArtifactRevision(
                artifact_id=prepared["prompt_source"]["path"],
                revision=prepared["prompt_sha256"],
            ),
            connection_id=inputs["execution"]["selection"]["connection_id"],
            model_id=inputs["execution"]["selection"]["model"],
        )
        body = {
            **control.model_dump(mode="json"),
            **body,
            "kind": "datamodel",
            "input_sha256": prepared["input_sha256"],
            "prompt_sha256": prepared["prompt_sha256"],
            "prepared": StoredModellingPreparation(
                payload=FrozenBlobRef(
                    path="@frozen/preparation.json", sha256=json_sha256(prepared)
                ),
                input_sha256=prepared["input_sha256"],
                prompt_sha256=prepared["prompt_sha256"],
                prompt_source=prepared["prompt_source"],
            ).model_dump(mode="json"),
        }
    at = values["created_at"]
    if isinstance(at, str):
        at = datetime.fromisoformat(at)
    return ThreadRepository.item_document(
        values["thread_id"],
        values["item_id"],
        values.get("sequence", 1),
        values["type"],
        body,
        at,
    )


def _item_record(values):
    return stored_item(_item_document(values))


async def _current_saved_payload():
    """Capture a real current scripted run and its frozen checkpoint chain."""
    recipe = yaml.safe_load(cq_only_recipe())
    seed = deepcopy(recipe["stages"][0])
    seed["id"] = "seed_questions"
    questions = recipe["stages"][0]
    questions["inputs"] = {"cqs": "seed_questions"}
    questions["messages"][-1]["template"] += "\nEarlier questions: {input.cqs}"
    recipe["stages"] = [seed, questions]
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=yaml.safe_dump(recipe), source=SOURCE
    )
    checkpoints = []

    async def checkpoint(leaf, _paused):
        checkpoints.append(leaf)

    async with CompletionService(
        MockAdapter(
            [completion_response(cq_response()), completion_response(cq_response())]
        )
    ) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            checkpoint=CheckpointPersistence(
                run_id="attempt-1", on_checkpoint=checkpoint
            ),
            bounded_executor=run_bounded,
        )
    output = encode_modelling_result(prepared, result)
    assert output.status == "proposed"
    at = datetime(2026, 9, 29, 10, tzinfo=UTC)
    control = make_attempt(prepared, ("thread-1:initial",)).model_copy(
        update={"attempt_id": "attempt-1"}
    )
    payload = {
        "thread": {
            "_id": "thread-1",
            "project_id": "rg",
            "owner_id": "alice",
            "task": "datamodel",
            "branch": "proposal",
        },
        "attempt": {
            "thread_id": "thread-1",
            "item_id": "attempt-1",
            "type": "attempt",
            "sequence": 2,
            "body": {
                **control.model_dump(mode="json"),
                "prepared": prepared.model_dump(mode="json"),
            },
            "created_at": at,
        },
        "draft": {
            "thread_id": "thread-1",
            "item_id": "draft-1",
            "type": "draft",
            "sequence": 5,
            "body": {
                "attempt_id": "attempt-1",
                "revision": 1,
                "content": output.model_dump(mode="json"),
            },
            "created_at": at,
        },
        "checkpoints": [
            {
                "thread_id": "thread-1",
                "item_id": f"attempt-1:checkpoint:{leaf.ordinal}",
                "type": "stage_checkpoint",
                "sequence": 3 + leaf.ordinal,
                "body": leaf.model_dump(mode="json"),
                "created_at": at,
            }
            for leaf in checkpoints
        ],
    }
    return payload


@pytest.mark.asyncio
async def test_current_frozen_provenance_ignores_current_parser_and_resolver(
    monkeypatch,
) -> None:
    payload = await _current_saved_payload()
    for item in (payload["attempt"], payload["draft"], *payload["checkpoints"]):
        if isinstance(item["created_at"], str):
            item["created_at"] = datetime.fromisoformat(item["created_at"])
    original = deepcopy(payload)

    def unavailable(*args, **kwargs):
        raise AssertionError("historical audit must not use today's prompt interpreter")

    from datamodel_workflow.generation import pipelines, prompts

    monkeypatch.setattr(prompts, "parse_prompt_set", unavailable)
    monkeypatch.setattr(pipelines, "parse_prompt_set", unavailable)
    monkeypatch.setattr(pipelines, "resolve_installed_pipeline", unavailable)

    class Rows:
        def __init__(self, values):
            self.values = values

        def sort(self, field, direction):
            assert (field, direction) == ("sequence", 1)
            return self

        async def to_list(self, length):
            assert length is None
            return [_item_document(value) for value in self.values]

    class Items:
        async def find_one(self, query):
            item = payload["draft" if query["type"] == "draft" else "attempt"]
            assert query["thread_id"] == item["thread_id"]
            assert query["item_id"] == item["item_id"]
            return _item_record(item)

        def find(self, query):
            assert query["thread_id"] == payload["thread"]["_id"]
            return Rows(
                payload["checkpoints"] if query["type"] == "stage_checkpoint" else []
            )

    async def get(thread_id, scope):
        assert thread_id == payload["thread"]["_id"] and scope.owner_id == "alice"
        documents = tuple(
            DocumentRef.model_validate(source["document"])
            for source in payload["attempt"]["body"]["prepared"]["inputs"]["evidence"][
                "sources"
            ]
        )
        return _thread_record(
            payload["thread"], documents, payload["attempt"]["created_at"]
        )

    async def recover_item(thread_id, scope):
        assert thread_id == payload["thread"]["_id"]

    async def item_for(thread, item_id):
        item = payload["draft" if item_id == payload["draft"]["item_id"] else "attempt"]
        assert thread.thread_id == item["thread_id"]
        return _item_record(item)

    async def checkpoint_items(thread, attempt_id):
        assert thread.thread_id == payload["thread"]["_id"]
        assert attempt_id == payload["attempt"]["item_id"]
        return [_item_record(item) for item in payload["checkpoints"]]

    async def submission_receipts(thread_id, scope, attempt_id):
        assert thread_id == payload["thread"]["_id"] and scope.owner_id == "alice"
        assert attempt_id == payload["attempt"]["item_id"]
        return ()  # Historical records have no reported response facts.

    async def prepared_for(thread, attempt_id=None):
        assert attempt_id == payload["attempt"]["item_id"]
        return prepared_run(payload["attempt"]["body"]["prepared"])

    repository = SimpleNamespace(
        decode_item=decode_fixture_item,
        prepared_for=prepared_for,
        items=Items(),
        get=get,
        recover_item=recover_item,
        item_for=item_for,
        checkpoint_items=checkpoint_items,
        submission_receipts=submission_receipts,
    )
    history = await load_draft_provenance(
        repository,
        ThreadScope(project_id="rg", owner_id="alice"),
        ModellingDraftRef(
            model_thread_id="thread-1", draft_item_id="draft-1", draft_revision=1
        ),
    )
    actual = draft_provenance_input(history)
    assert actual == draft_provenance_input(history)
    assert (
        actual.sha256
        == "473fbd2c4800d760e03d8c015edd28c05d7af7fcc4c3b75457c3bbbde811b1c6"
    )
    assert payload == original
    graph = Graph().parse(data=actual.content, format="nt")
    assert (
        graph.query(f"""ASK {{
      ?attempt a <{PROV.Activity}> ; <{PROV.used}> ?requested .
      ?requested a <{PROV.Entity}> ; <{DCTERMS.type}> "requested_model" .
    }}""").askAnswer
        is True
    )
    assert not list(graph.subjects(RDF.type, PROV.SoftwareAgent))
    outcomes = {
        str(label).split(":")[0]: entity
        for entity in graph.subjects(RDF.type, PROV.Entity)
        for label in graph.objects(entity, DCTERMS.identifier)
        if str(label).startswith(("seed_questions:", "questions:"))
    }
    activity = graph.value(outcomes["questions"], PROV.wasGeneratedBy)
    assert (activity, PROV.used, outcomes["seed_questions"]) in graph
    workflow = history.drafts[0].prepared.resolved_workflow
    assert workflow is not None
    if workflow is not None:
        assert workflow.stages[-1].inputs == {"cqs": "seed_questions"}
        assert "{block.instruction}" not in workflow.stages[-1].messages[0].template
        assert workflow.stages[-1].feedback
        assert (
            workflow.model_dump(mode="json")
            == payload["attempt"]["body"]["prepared"]["resolved_workflow"]
        )
    assert b"Alice petitioned" not in actual.content


@pytest.mark.asyncio
async def test_saved_workflow_hash_and_execution_units_cannot_change_after_preparation() -> (
    None
):
    payload = await _current_saved_payload()
    prepared = payload["attempt"]["body"]["prepared"]
    prepared["resolved_workflow"]["prompt_set"]["stages"][-1]["inputs"] = {}
    with pytest.raises(IntegrityViolation) as rejection:
        verified_saved_output(
            prepared_run(payload["attempt"]["body"]["prepared"]),
            _item_record(payload["attempt"]),
            _item_record(payload["draft"]),
            project_id="rg",
            branch="proposal",
        )
    assert rejection.value.code == "integrity_violation"
    prepared["resolved_workflow_sha256"] = json_sha256(prepared["resolved_workflow"])
    prepared["resolved_workflow"]["execution_units"][-1][1] = "invented-source"
    prepared["resolved_workflow_sha256"] = json_sha256(prepared["resolved_workflow"])
    with pytest.raises(IntegrityViolation) as rejection:
        verified_saved_output(
            prepared_run(payload["attempt"]["body"]["prepared"]),
            _item_record(payload["attempt"]),
            _item_record(payload["draft"]),
            project_id="rg",
            branch="proposal",
        )
    assert rejection.value.code == "integrity_violation"


def _history() -> DraftProvenance:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=cq_only_recipe(), source=SOURCE
    )
    proposal = CQProposal(
        questions=(
            ProposedQuestion(
                id="who",
                question="Who petitioned?",
                rationale="Check the named petitioner.",
            ),
        )
    )
    failed = DurableStage(
        stage_id="questions",
        source_id=None,
        proposal_kind="cq",
        proposal=proposal,
        report=StageReport(valid=False),
        transcript=(),
        usage_by_call=(),
        rounds=(),
        candidate=None,
    )
    output = ModellingOutput(
        kind="cqs",
        status="needs_review",
        input_sha256=prepared.input_sha256,
        prompt_sha256=prepared.prompt_sha256,
        report=StageReport(valid=False),
        stages=(failed,),
        assistant_messages=(),
    )
    at = datetime(2026, 9, 29, 10, tzinfo=UTC)
    attempt = {
        "thread_id": "thread-1",
        "item_id": "attempt-1",
        "type": "attempt",
        "body": {"prepared": prepared.model_dump(mode="json")},
        "created_at": at,
    }
    draft = {
        "thread_id": "thread-1",
        "item_id": "draft-1",
        "type": "draft",
        "body": {
            "attempt_id": "attempt-1",
            "revision": 1,
            "content": output.model_dump(mode="json"),
        },
        "created_at": at,
    }
    thread = {
        "_id": "thread-1",
        "project_id": "rg",
        "owner_id": "alice",
        "task": "datamodel",
        "branch": "proposal",
    }
    saved = SavedModellingDraft(
        _thread_record(thread, (), at),
        _item_record(draft),
        _item_record(attempt),
        prepared,
        output,
    )
    return DraftProvenance((saved,), (), (), (), ())


@pytest.mark.integration
@pytest.mark.asyncio
async def test_submission_facts_are_owner_attempt_scoped_without_private_content(
    model_http,
):
    client, service, database, state = model_http
    current, _ = await saved_model_draft(client, service, state, "receipt-model")
    pointer = current["current_draft"]
    draft = await database.thread_items.find_one(
        {"thread_id": "receipt-model", "item_id": pointer["item_id"]}
    )
    attempt_id = draft["body"]["attempt_id"]
    context = UsageContext(
        project_id="rg", thread_id="receipt-model", attempt_id=attempt_id
    )
    meter = ConnectionUsageService(database)
    reported_runtime = CompletionRuntimeFacts(
        adapter_id="ObservedAdapter",
        gta_version="0.0.test",
        gta_revision="a" * 40,
        cli_name="synthetic-native",
        cli_version="1.test",
    )
    for index, owner in enumerate(("alice", "bob")):
        await meter.reserve(
            owner,
            "installation",
            "test",
            UsageReservation(
                reservation_id=f"receipt-{index}",
                estimated_tokens=10,
                max_output_tokens=20,
                requested_model="requested-model",
                request_sha256=str(index) * 64,
            ),
            context=context,
        )
        assert await meter.finalize(
            owner,
            "installation",
            f"receipt-{index}",
            None,
            response_facts=ProviderResponseFacts(
                provider_model="observed-model",
                request_id=f"reported-id-{index}",
                runtime_facts=reported_runtime,
            ),
        )
    # An old receipt remains unknown; no current adapter/model/version is substituted.
    await meter.reserve(
        "alice",
        "installation",
        "test",
        UsageReservation(
            reservation_id="legacy-receipt", estimated_tokens=10, max_output_tokens=20
        ),
        context=context,
    )
    await meter.finalize("alice", "installation", "legacy-receipt", None)
    repository = ThreadRepository(database)
    scope = ThreadScope(project_id="rg", owner_id="alice")
    receipts = await repository.submission_receipts("receipt-model", scope, attempt_id)
    assert {value.receipt_id for value in receipts} == {"receipt-0", "legacy-receipt"}
    assert receipts[0].response_facts.runtime_facts == reported_runtime
    assert receipts[1].response_facts is None and receipts[1].request_sha256 is None
    from datamodel_workflow.core.errors import ResourceNotFound

    with pytest.raises(ResourceNotFound):
        await repository.submission_receipts(
            "receipt-model", scope.model_copy(update={"owner_id": "bob"}), attempt_id
        )
    with pytest.raises(ResourceNotFound):
        await repository.submission_receipts("receipt-model", scope, "wrong-attempt")
    path = (
        f"/api/threads/receipt-model/drafts/{pointer['item_id']}/provenance?revision=1"
    )
    response = await client.get(path)
    assert response.status_code == 200, response.text
    text = response.json()["content"]
    graph = Graph().parse(data=text, format="nt")
    assert "reported-id-0" in text and "reported-id-1" not in text
    runtime = next(graph.subjects(DCTERMS.identifier, Literal("ObservedAdapter")))
    metadata = next(graph.subjects(DCTERMS.subject, runtime))
    assert json.loads(
        str(graph.value(metadata, PROV.value))
    ) == reported_runtime.model_dump(mode="json")
    assert not list(graph.objects(metadata, DCTERMS.description))
    observed = next(graph.subjects(DCTERMS.identifier, Literal("test/observed-model")))
    assert (observed, RDF.type, PROV.SoftwareAgent) in graph
    requested = next(
        graph.subjects(DCTERMS.identifier, Literal("test/requested-model"))
    )
    assert (requested, RDF.type, PROV.SoftwareAgent) not in graph
    assert (requested, DCTERMS.type, Literal("requested_model")) in graph
    assert len(list(graph.subject_objects(DCTERMS.isPartOf))) >= 2
    assert "Alice petitioned" not in text and "dummy-secret" not in text
    assert "response_facts" not in json.dumps(draft["body"]["content"])


def test_failed_saved_stage_has_origin_without_invented_checkpoint_or_private_text() -> (
    None
):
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
    assert (
        len(
            [
                node
                for node in entities
                if any(
                    "questions:" in str(label)
                    for label in parsed.objects(node, DCTERMS.identifier)
                )
            ]
        )
        == 1
    )
    stage_entity = next(
        node
        for node in entities
        if any(
            "questions:" in str(label)
            for label in parsed.objects(node, DCTERMS.identifier)
        )
    )
    assert (stage_entity, PROV.wasGeneratedBy, None) in parsed
    assert not any("checkpoint" in str(node) for node in entities)
    assert not list(parsed.triples((None, PROV.startedAtTime, None)))
    assert not list(parsed.triples((None, PROV.endedAtTime, None)))
    assert not list(parsed.triples((None, RDF.type, PROV.SoftwareAgent)))
    assert not list(parsed.triples((None, PROV.qualifiedAssociation, None)))
    assert _iri("rg", "entity:draft", ("thread-1", "draft-1")) != _iri(
        "other-project",
        "entity:draft",
        ("thread-1", "draft-1"),
    )


def _assertion_history(kind, *, quote="Alice"):
    saved = _history().drafts[0]
    prepared = prepare_modelling(
        modelling_inputs(),
        source=SOURCE,
        prompt_yaml=artifact_recipe("abox")
        if kind == "abox"
        else bundled_modelling_prompt(),
    )
    model = json.loads(model_response())
    model["evidence"][0]["quote"] = quote
    proposals = (
        {
            "abox": ABoxProposal.model_validate_json(
                json.dumps({key: model[key] for key in ("summary", "abox", "evidence")})
            )
        }
        if kind == "abox"
        else {
            "plan": PlanProposal.model_validate_json(plan_response()),
            "turtle": ModelProposal.model_validate_json(json.dumps(model)),
        }
    )
    stages = tuple(
        saved.output.stages[0].model_copy(
            update={
                "stage_id": stage_id,
                "proposal_kind": "plan" if stage_id == "plan" else kind,
                "proposal": proposal,
            }
        )
        for stage_id, proposal in proposals.items()
    )
    output = saved.output.model_copy(
        update={
            "kind": "abox" if kind == "abox" else "datamodel",
            "stages": stages,
            "input_sha256": prepared.input_sha256,
            "prompt_sha256": prepared.prompt_sha256,
        }
    )
    attempt = _item_record(
        {
            "thread_id": "thread-1",
            "item_id": "attempt-1",
            "type": "attempt",
            "body": {"prepared": prepared.model_dump(mode="json")},
            "created_at": saved.attempt.created_at,
        }
    )
    draft = _item_record(
        {
            "thread_id": "thread-1",
            "item_id": "draft-1",
            "type": "draft",
            "body": {
                "attempt_id": "attempt-1",
                "revision": 1,
                "content": output.model_dump(mode="json"),
            },
            "created_at": saved.draft.created_at,
        }
    )
    verified_saved_output(prepared, attempt, draft, project_id="rg", branch="proposal")
    return DraftProvenance(
        (
            replace(
                saved, prepared=prepared, output=output, attempt=attempt, draft=draft
            ),
        ),
        (),
        (),
        (),
        (),
    )


@pytest.mark.parametrize("kind", ("abox", "model"))
@pytest.mark.parametrize("quote,expected", (("Alice", 1), ("invented", 0)))
def test_failed_saved_model_or_abox_claims_project_only_exact_grounding(
    kind, quote, expected
):
    history = _assertion_history(kind, quote=quote)
    projected = draft_provenance_input(history)
    graph = Graph().parse(data=projected.content, format="nt")
    assert len(list(graph.subjects(RDF.type, OA.TextPositionSelector))) == expected
    assertion = next(graph.subjects(DCTERMS.type, Literal("explicit")))
    action = graph.value(assertion, PROV.wasGeneratedBy)
    assert (action, RDF.type, PROV.Activity) in graph
    assert not list(graph.objects(action, PROV.wasAssociatedWith))
    assert b"invented" not in projected.content


def test_saved_stage_sequence_is_checked_before_audit_or_reuse() -> None:
    saved = _history().drafts[0]
    changed = saved.draft.body.content.model_dump(mode="json")
    changed["stages"] = [{**changed["stages"][0], "stage_id": "invented"}]
    draft = saved.draft.model_copy(
        update={
            "body": saved.draft.body.model_copy(
                update={
                    "content": ModellingOutput.model_validate_json(json.dumps(changed))
                }
            )
        }
    )
    with pytest.raises(IntegrityViolation) as rejection:
        verified_saved_output(
            saved.prepared, saved.attempt, draft, project_id="rg", branch="proposal"
        )
    assert rejection.value.code == "integrity_violation"
    changed_kind = saved.draft.body.content.model_dump(mode="json")
    changed_kind["stages"] = [{**changed_kind["stages"][0], "proposal_kind": "model"}]
    draft = saved.draft.model_copy(
        update={
            "body": saved.draft.body.model_copy(
                update={
                    "content": ModellingOutput.model_validate_json(
                        json.dumps(changed_kind)
                    )
                }
            )
        }
    )
    with pytest.raises(IntegrityViolation) as rejection:
        verified_saved_output(
            saved.prepared, saved.attempt, draft, project_id="rg", branch="proposal"
        )
    assert rejection.value.code == "integrity_violation"


def test_declared_selected_cq_cannot_disappear_from_saved_stage_lineage() -> None:
    saved = _history().drafts[0]
    recipe = yaml.safe_load(saved.prepared.prompt_yaml)
    recipe["stages"][0]["inputs"] = {"cqs": "prepared.cqs"}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.cqs}"
    prompt_yaml = yaml.safe_dump(recipe)
    prompt_sha256 = utf8_sha256(prompt_yaml)
    assert saved.prepared.resolved_workflow is not None
    workflow = saved.prepared.resolved_workflow.model_copy(
        update={
            "prompt_sha256": prompt_sha256,
            "prompt_set": saved.prepared.resolved_workflow.prompt_set.model_copy(
                update={
                    "stages": tuple(
                        stage.model_copy(
                            update={
                                "messages": expanded_stage_messages(
                                    parse_prompt_set(prompt_yaml), stage.id
                                )
                            }
                        )
                        for stage in parse_prompt_set(prompt_yaml).stages
                    ),
                }
            ),
        }
    )
    prepared = saved.prepared.model_copy(
        update={
            "prompt_yaml": prompt_yaml,
            "prompt_sha256": prompt_sha256,
            "resolved_workflow": workflow,
            "resolved_workflow_sha256": json_sha256(workflow.model_dump(mode="json")),
        }
    )
    output = saved.output.model_copy(update={"prompt_sha256": prompt_sha256})
    attempt = saved.attempt.model_copy(
        update={
            "body": saved.attempt.body.model_copy(
                update={"prompt_sha256": prepared.prompt_sha256}
            )
        }
    )
    draft = saved.draft.model_copy(
        update={"body": saved.draft.body.model_copy(update={"content": output})}
    )
    malformed = replace(
        saved, attempt=attempt, draft=draft, prepared=prepared, output=output
    )
    verified_saved_output(prepared, attempt, draft, project_id="rg", branch="proposal")
    with pytest.raises(IntegrityViolation) as rejection:
        draft_provenance_input(DraftProvenance((malformed,), (), (), (), ()))
    assert rejection.value.code == "integrity_violation"


def test_review_receipt_uses_saved_actor_and_exact_draft_without_call_text() -> None:
    history = _history()
    saved = history.drafts[0]
    body = {
        "draft_item_id": "draft-1",
        "draft_revision": 1,
        "decision": "changes_requested",
        "reviewer_id": "alice",
        "input_sha256": saved.prepared.input_sha256,
        "prompt_sha256": saved.prepared.prompt_sha256,
        "output_sha256": json_sha256(saved.draft.body.content.model_dump(mode="json")),
    }
    review = {
        "thread_id": "thread-1",
        "item_id": "review-1",
        "type": "cq_review",
        "body": body,
        "created_at": saved.draft.created_at,
    }
    graph = draft_provenance_input(
        DraftProvenance(
            history.drafts,
            (),
            (_item_record(review),),
            (),
            (),
        )
    ).content.decode("utf-8")
    assert "changes_requested" in graph
    assert "Alice petitioned" not in graph


def test_reused_artifact_keeps_origin_and_transitive_source_evidence() -> None:
    saved = _history().drafts[0]
    proposal = saved.output.stages[0].proposal
    reference = source_document("s2", "Earlier source evidence.").document
    selected = SelectedSavedArtifact(
        alias="earlier_questions",
        kind="cqs",
        proposal=proposal,
        origin=SavedArtifactOrigin(
            thread_id="prior-thread",
            attempt_id="prior-attempt",
            item_id="prior-draft",
            stage_id="questions",
            sha256=json_sha256(proposal.model_dump(mode="json")),
            created_at="2026-09-28T10:00:00Z",
            draft_revision=1,
        ),
        evidence_documents=(reference,),
    )
    recipe = yaml.safe_load(saved.prepared.prompt_yaml)
    recipe["external_inputs"] = {selected.alias: "cqs"}
    recipe["stages"][0]["inputs"] = {"cqs": f"external.{selected.alias}"}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.cqs}"
    prepared = prepare_modelling(
        saved.prepared.inputs.model_copy(
            update={
                "reuse": saved.prepared.inputs.reuse.model_copy(
                    update={"selected_artifacts": (selected,)}
                )
            }
        ),
        prompt_yaml=yaml.safe_dump(recipe),
        source=SOURCE,
    )
    output = saved.output.model_copy(
        update={
            "input_sha256": prepared.input_sha256,
            "prompt_sha256": prepared.prompt_sha256,
        }
    )
    saved = replace(saved, prepared=prepared, output=output)
    assert reference in prepared_evidence_documents(prepared)
    result = draft_provenance_input(DraftProvenance((saved,), (), (), (), ()))
    graph = Graph().parse(data=result.content, format="nt")
    reused = next(
        graph.subjects(
            DCTERMS.identifier,
            Literal(
                f"prior-thread/prior-draft/questions#{selected.origin.sha256}",
            ),
        )
    )
    attempt = _iri("rg", "activity:attempt", ("thread-1", "attempt-1"))
    assert (attempt, PROV.used, reused) in graph
    assert (reused, PROV.wasGeneratedBy, attempt) not in graph
    assert len(list(graph.subjects(PROV.used, reused))) == 2
    source = _iri("rg", "entity:document", reference.model_dump(mode="json"))
    assert (reused, PROV.wasDerivedFrom, source) in graph
    record = _iri(
        "rg",
        "entity:saved-record",
        ("prior-thread", "prior-draft", 1),
    )
    assert graph.value(record, PROV.generatedAtTime).toPython() == datetime(
        2026,
        9,
        28,
        10,
        tzinfo=UTC,
    )
    assert b"Earlier source evidence." not in result.content
    assert b"earlier_questions" not in result.content


@pytest.mark.integration
@pytest.mark.asyncio
async def test_owner_download_historical_source_exclusion_and_human_revision(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, _ = await saved_model_draft(client, service, state, "provenance-model")
    original_id = current["current_draft"]["item_id"]
    original_path = (
        f"/api/threads/provenance-model/drafts/{original_id}/provenance?revision=1"
    )
    first = await client.get(original_path)
    assert first.status_code == 200, first.text
    assert first.json()["format"] == "nt"
    assert (await client.get(original_path)).json() == first.json()
    assert (
        await client.get(original_path, headers={"x-test-owner": "bob"})
    ).status_code == 404
    original_graph = Graph().parse(data=first.json()["content"], format="nt")
    named = {
        str(label).split(":", 1)[0]: entity
        for entity in original_graph.subjects(RDF.type, PROV.Entity)
        for label in original_graph.objects(entity, DCTERMS.identifier)
        if str(label).startswith(("plan:", "turtle:"))
    }
    assert {"plan", "turtle"} <= set(named)
    model_activity = next(original_graph.objects(named["turtle"], PROV.wasGeneratedBy))
    assert (model_activity, PROV.used, named["plan"]) in original_graph
    assert not list(original_graph.subjects(RDF.type, PROV.SoftwareAgent))
    assertion = next(original_graph.subjects(RDF.type, RDF.Statement))
    assert (assertion, RDF.subject, URIRef(EX + "p1")) in original_graph
    assert (assertion, RDF.predicate, URIRef(EX + "petitioner")) in original_graph
    assert (assertion, RDF.object, URIRef(EX + "alice")) in original_graph
    assert (assertion, PROV.wasGeneratedBy, model_activity) in original_graph
    assert len(list(original_graph.subjects(RDF.type, OA.TextPositionSelector))) == 1

    state["excluded_sources"] = {state["sources"]["s1"].document}
    assert (await client.get(original_path)).json() == first.json()
    original = await database.thread_items.find_one(
        {
            "thread_id": "provenance-model",
            "item_id": original_id,
        }
    )
    assert original is not None
    original_model = (await hydrated_item_document(service.repository, original))[
        "body"
    ]["content"]["stages"][-1]["proposal"]
    changed_tbox = original_model["tbox"] + (
        "\n<https://example.org/own#Petition> "
        '<http://www.w3.org/2000/01/rdf-schema#comment> "human correction" .\n'
    )
    correction = {
        "expected_revision": current["revision"],
        "draft_item_id": original_id,
        "draft_revision": 1,
        "tbox": changed_tbox,
        "abox": original_model["abox"],
        "shapes": original_model["shapes"],
    }
    assert (
        await client.put("/api/threads/provenance-model/model-draft", json=correction)
    ).status_code == 403
    state["excluded_sources"] = set()
    revised = await client.put(
        "/api/threads/provenance-model/model-draft", json=correction
    )
    assert revised.status_code == 200, revised.text
    revised_id = revised.json()["current_draft"]["item_id"]
    revised_path = (
        f"/api/threads/provenance-model/drafts/{revised_id}/provenance?revision=2"
    )
    response = await client.get(revised_path)
    assert response.status_code == 200, response.text
    graph = Graph().parse(data=response.json()["content"], format="nt")
    revisions = {
        str(label).split("#")[1].split(":")[0]: entity
        for entity in graph.subjects(RDF.type, PROV.Entity)
        for label in graph.objects(entity, DCTERMS.identifier)
        if str(label).startswith("provenance-model/")
    }
    assert (revisions["2"], PROV.wasRevisionOf, revisions["1"]) in graph
    edit_activity = next(graph.objects(revisions["2"], PROV.wasGeneratedBy))
    assert (edit_activity, RDF.type, PROV.Activity) in graph
    assert (edit_activity, PROV.wasAssociatedWith, None) in graph
    assert not list(graph.subjects(RDF.type, PROV.SoftwareAgent))
    assert len(list(graph.subjects(RDF.type, OA.TextPositionSelector))) == 2
    edited_assertion = next(
        node
        for node in graph.subjects(RDF.type, RDF.Statement)
        if (node, PROV.wasGeneratedBy, edit_activity) in graph
    )
    assert (edited_assertion, PROV.wasDerivedFrom, revisions["2"]) in graph
    assert (edited_assertion, PROV.wasGeneratedBy, model_activity) not in graph
    content = response.json()["content"]
    assert "human correction" not in content
    assert "Alice petitioned" not in content
    revised_record = await database.thread_items.find_one(
        {
            "thread_id": "provenance-model",
            "item_id": revised_id,
        }
    )
    foreign = source_document(
        "foreign", "private foreign evidence"
    ).document.model_copy(
        update={"project_id": "foreign-project"},
    )
    await database.thread_items.update_one(
        {"thread_id": "provenance-model", "item_id": revised_id},
        {
            "$set": {
                "body.human_model_edit.evidence_documents": [
                    foreign.model_dump(mode="json")
                ]
            }
        },
    )
    unrelated = await client.get(revised_path)
    assert unrelated.status_code == 500
    assert unrelated.json()["detail"]["code"] == "integrity_violation"
    assert "foreign" not in unrelated.text
    await database.thread_items.update_one(
        {"thread_id": "provenance-model", "item_id": revised_id},
        {
            "$set": {
                "body.human_model_edit.evidence_documents": revised_record["body"][
                    "human_model_edit"
                ]["evidence_documents"]
            }
        },
    )
    assert (await client.get(revised_path)).json() == response.json()
    await database.thread_items.update_one(
        {"thread_id": "provenance-model", "item_id": revised_id},
        {"$set": {"body.human_model_edit.parent_output_sha256": "0" * 64}},
    )
    corrupted = await client.get(revised_path)
    assert corrupted.status_code == 500
    assert corrupted.json()["detail"]["code"] == "integrity_violation"
    assert "parent" not in corrupted.text
