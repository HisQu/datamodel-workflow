"""One real NER/OPA recipe over one source and the identical batch path."""

import json

import pytest
from rdflib.namespace import DCTERMS, PROV, RDF
from rdflib import Literal
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.pipeline.batch import BatchPorts, BatchService
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from tests.pipeline.fixtures import (
    accept_result,
    model_response,
    plan_response,
    prepared,
    scripted_service,
    source_document,
    ontology_context,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [1, 3])
async def test_ner_opa_pauses_resumes_and_accepts_with_provenance(count):
    documents = tuple(source_document(f"doc{i}") for i in range(count))
    completed = []

    async def execute(value):
        async with scripted_service(
            [
                'Header:\nEntities: [Person: "Alice"]\nSubentries:',
                plan_response(),
                model_response(),
            ]
        ) as service:
            saved = []

            async def save(checkpoint):
                saved.append(checkpoint)

            ports = RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded, accept=accept_result),
                save,
            )
            paused = await run(value, ports)
            assert paused.status == "paused"
            assert paused.pending_step_id == "review"
            assert len(paused.checkpoints) == 3
            assert paused.checkpoints[-1].calls_used == 3
            assert all(
                checkpoint.sampling_by_call == (None,)
                for checkpoint in paused.checkpoints
            )
            human = {
                "review": HumanInput(
                    step_id="review",
                    actor_id="owner",
                    reason="Checked the exact sample and proposal",
                    payload={"decision": "accept"},
                ),
                "accept": HumanInput(
                    step_id="accept",
                    actor_id="owner",
                    reason="Accept this reviewed model",
                    payload={"operation_id": value.run_id + ":accept"},
                ),
            }
            result = await run(
                value, ports, resume=paused.checkpoints, human_inputs=human
            )
            assert result.status == "complete"
            assert len(saved) == 5
            assert result.checkpoints[:3] == paused.checkpoints
            assert all(
                checkpoint.sampling_by_call == ()
                for checkpoint in result.checkpoints[3:]
            )
            assert result.checkpoints[-1].calls_used == 3
            assert result.checkpoints[-1].result.reference.kind == "accepted"
            assert all(
                checkpoint.result.report.valid for checkpoint in result.checkpoints
            )
            assert result.checkpoints[-1].result.payload[
                "target"
            ] == result.checkpoints[2].result.reference.model_dump(mode="json")
            graph = build_provenance(
                value, result.checkpoints, REGISTRY, bounded_executor=run_bounded
            )
            assert len(tuple(graph.subjects(RDF.type, PROV.Plan))) == 1
            assert len(tuple(graph.subjects(RDF.type, PROV.Activity))) >= 5
            assert len(tuple(graph.triples((None, PROV.wasGeneratedBy, None)))) >= 5
            completed.append(result)
            return result

    async def create(recipe, selected, automation):
        value = await prepared(REGISTRY, documents=selected, automation=automation)
        assert value.recipe == recipe
        return value

    template = await prepared(REGISTRY, documents=(documents[0],))
    if count == 1:
        await execute(template)
    else:
        results = await BatchService(BatchPorts(create, execute)).start_batch(
            template.recipe, documents, AutomationPolicy()
        )
        assert len(results) == 3
    assert len(completed) == count


@pytest.mark.asyncio
async def test_failed_parse_retains_exchange_and_rejects_resume():
    value = await prepared(REGISTRY)
    async with scripted_service(["not an annotation"]) as service:
        saved = []

        async def save(checkpoint):
            saved.append(checkpoint)

        ports = RunPorts(
            REGISTRY, build_provider_execution(service), StepServices(run_bounded), save
        )
        failed = await run(value, ports)
        assert failed.status == "invalid"
        assert len(saved) == 1
        assert not saved[0].report.valid
        assert saved[0].report.issues
        assert saved[0].turns[0].raw_response == "not an annotation"
        with pytest.raises(InvalidRequest) as rejected:
            await run(value, ports, resume=failed.checkpoints)
        assert rejected.value.code == "pipeline.resume_invalid"


@pytest.mark.asyncio
@pytest.mark.parametrize("worker_mode", [False, True])
async def test_access_revocation_after_response_retains_failed_audit_and_blocks_replay(
    worker_mode,
):
    from gta.completion import (
        CompletionResponse,
        CompletionService,
        Message,
        MockAdapter,
        Usage,
    )
    from gta.completion.models import SamplingSettings
    from datamodel_workflow.pipeline.models import Checkpoint
    from datamodel_workflow.runtime.pipeline_storage import PipelineStore
    from datamodel_workflow.threads.pipeline import (
        CheckpointBody,
        PipelineWorker,
        RunNeedsInput,
        StatusBody,
    )
    from tests.pipeline.fixtures import Database

    value = await prepared(REGISTRY, name="annotation")
    cause = RunNeedsInput("result_unavailable")
    reply = CompletionResponse(
        message=Message(
            role="assistant",
            content='Header:\nEntities: [Person: "Alice"]\nSubentries:',
        ),
        usage=Usage(input_tokens=7, output_tokens=3),
        sampling=SamplingSettings(temperature=0.4, source="model_default"),
    )
    adapter = MockAdapter([reply])

    async def check_access():
        if adapter.requests:
            raise cause

    service = CompletionService(adapter)
    saved = []

    async def save(checkpoint):
        saved.append(Checkpoint.model_validate_json(checkpoint.model_dump_json()))

    def ports(save_checkpoint):
        return RunPorts(
            REGISTRY,
            build_provider_execution(service, before_sensitive_use=check_access),
            StepServices(run_bounded),
            save_checkpoint,
        )

    if worker_mode:
        store = PipelineStore(Database())
        thread = await store.enqueue(value, branch="main")
        thread = await store.append(
            thread,
            StatusBody(status="running"),
            actor_id="dmw",
            changes={"status": "running", "claim_token": "claim"},
        )

        async def build_ports(preparation, current, save_checkpoint):
            return ports(save_checkpoint)

        outcome = await PipelineWorker(store, build_ports).execute(thread)
        current = await store.get(thread.thread_id, value.scope)
        saved = list(await store.checkpoints(current))
        assert outcome.status == "invalid" and outcome.checkpoints == tuple(saved)
        assert (current.status, current.claim_token) == ("draft", None)
        assert current.items[-1].body == StatusBody(
            status="draft", reason="result_unavailable"
        )
        assert sum(isinstance(item.body, CheckpointBody) for item in current.items) == 1
    else:
        with pytest.raises(RunNeedsInput) as rejected:
            await run(value, ports(save))
        assert rejected.value is cause

    assert len(saved) == 1 and len(adapter.requests) == 1
    checkpoint = saved[0]
    assert not checkpoint.report.valid and checkpoint.result is None
    assert {issue.code for issue in checkpoint.report.issues} == {"stage_interrupted"}
    assert checkpoint.calls_used == 1
    assert checkpoint.turns[0].raw_response == reply.message.content
    assert not checkpoint.turns[0].report.valid
    assert checkpoint.transcript[-1].content == reply.message.content
    assert checkpoint.usage_by_call[0].model_dump() == reply.usage.model_dump()
    assert checkpoint.sampling_by_call[0].temperature == 0.4
    assert checkpoint.sampling_by_call[0].source == "model_default"
    with pytest.raises(InvalidRequest) as rejected_resume:
        await run(value, ports(save), resume=tuple(saved))
    assert rejected_resume.value.code == "pipeline.resume_invalid"
    assert len(saved) == 1 and len(adapter.requests) == 1


@pytest.mark.asyncio
async def test_resume_rejects_modified_input_hash():
    value = await prepared(REGISTRY)
    async with scripted_service(
        [
            'Header:\nEntities: [Person: "Alice"]\nSubentries:',
            plan_response(),
            model_response(),
        ]
    ) as service:

        async def save(_checkpoint):
            pass

        ports = RunPorts(
            REGISTRY, build_provider_execution(service), StepServices(run_bounded), save
        )
        paused = await run(value, ports)
        assert paused.status == "paused"
        changed = paused.checkpoints[0].model_copy(update={"input_sha256": "0" * 64})
        with pytest.raises(IntegrityViolation) as rejected:
            await run(value, ports, resume=(changed,))
        assert rejected.value.code == "integrity_violation"


@pytest.mark.asyncio
@pytest.mark.parametrize("calls", [1, 2])
async def test_tool_only_failure_checkpoint_records_transcript_usage_and_provenance(
    monkeypatch,
    calls,
):
    from datamodel_workflow.core.completion import Message, ToolCall, Usage
    from datamodel_workflow.core.reports import Issue, StageReport
    from datamodel_workflow.generation.execution import StageExecution
    from datamodel_workflow.pipeline.models import Checkpoint

    value = await prepared(REGISTRY)
    transcript = (
        Message(role="assistant", content="Recipe example, not a provider response"),
        Message(
            role="assistant",
            tool_calls=(
                ToolCall(
                    id="search", name="corpus_search", arguments={"query": "Alice"}
                ),
            ),
        ),
        Message(
            role="tool", tool_call_id="search", content='{"receipt_id":"recorded"}'
        ),
    )
    if calls == 2:
        transcript = (
            *transcript,
            Message(role="user", content="Correct the answer"),
            Message(role="assistant", content="invalid correction"),
        )
    from datamodel_workflow.core.completion import SamplingSettings

    usage = (Usage(input_tokens=4, output_tokens=3),) * calls
    sampling = (SamplingSettings(temperature=0.2, source="request"), None)[:calls]

    async def execute(*args, **kwargs):
        return StageExecution(
            None,
            StageReport(
                valid=False,
                issues=(
                    Issue(
                        code="rate_limited", location="request", message="interrupted"
                    ),
                ),
            ),
            (),
            transcript,
            usage,
            sampling,
        )

    monkeypatch.setattr("datamodel_workflow.pipeline.runner.run_stage", execute)
    saved = []

    async def save(checkpoint):
        saved.append(Checkpoint.model_validate_json(checkpoint.model_dump_json()))

    failed = await run(
        value,
        RunPorts(
            REGISTRY, build_provider_execution(None), StepServices(run_bounded), save
        ),
    )
    assert failed.status == "invalid"
    assert saved[0].sampling_by_call == sampling
    assert saved[0].turns == ()
    assert saved[0].transcript == transcript and saved[0].usage_by_call == usage
    graph = build_provenance(
        value, tuple(saved), REGISTRY, bounded_executor=run_bounded
    )
    exchanges = tuple(graph.subjects(DCTERMS.type, Literal("model-exchange")))
    assert len(exchanges) == calls
    recorded = json.loads(str(graph.value(exchanges[0], PROV.value)))
    assert recorded["response"] in [
        message.model_dump(mode="json")
        for message in transcript[1:]
        if message.role == "assistant"
    ]
    assert recorded["usage"] == usage[0].model_dump(mode="json")
    assert graph.value(exchanges[0], PROV.wasDerivedFrom) is not None
    assert saved[0].model_dump_json() in {
        str(item) for item in graph.objects(None, PROV.value)
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("slow_phase", ["produce", "check"])
async def test_run_deadline_bounds_computed_production_and_check(slow_phase):
    import asyncio
    from dataclasses import replace
    from pydantic import BaseModel
    from datamodel_workflow.core.content_hash import json_sha256
    from datamodel_workflow.core.reports import StageReport
    from datamodel_workflow.pipeline.context import _input_facts
    from datamodel_workflow.steps.registry import ResultCodec, StepRegistry

    class Output(BaseModel):
        value: str

    async def produce(frame):
        if slow_phase == "produce":
            await asyncio.Event().wait()
        return Output(value="computed")

    async def check(output, frame):
        if slow_phase == "check":
            await asyncio.Event().wait()
        return StageReport(valid=True)

    spec = replace(
        REGISTRY.get("annotate"),
        mode="computed",
        produce=produce,
        check=check,
        output=ResultCodec("computed", Output, "urn:dmw:computed"),
    )
    registry = StepRegistry({**REGISTRY.specs, "annotate": spec})
    value = await prepared(REGISTRY)
    value = value.model_copy(
        update={"limits": value.limits.model_copy(update={"deadline_seconds": 0.01})}
    )
    value = value.model_copy(update={"input_sha256": json_sha256(_input_facts(value))})
    saved = []

    async def save(checkpoint):
        saved.append(checkpoint)

    failed = await run(
        value,
        RunPorts(
            registry, build_provider_execution(None), StepServices(run_bounded), save
        ),
    )
    assert failed.status == "invalid" and len(saved) == 1
    assert saved[0].calls_used == 0
    assert {issue.code for issue in saved[0].report.issues} == {"run_deadline_exceeded"}


@pytest.mark.asyncio
@pytest.mark.parametrize("remote", [False, True])
async def test_model_check_retains_observed_unassessed_and_store_evidence(remote):
    from datamodel_workflow.datamodel.validation.store_execution import (
        StoreCapabilities,
        StoreSelection,
        StoreReply,
    )
    from datamodel_workflow.pipeline.models import RecordedRun
    from datamodel_workflow.pipeline.recording import verified_recorded_results
    from datamodel_workflow.routes.pipeline import RecordedRunView
    from datamodel_workflow.routes.pipeline_views import modelling
    from datamodel_workflow.datamodel.design.proposals import ModelProposal

    from datamodel_workflow.datamodel.design.checking import EvidenceRequirements

    value = await prepared(
        REGISTRY,
        extra_context={
            "ontology": ontology_context(),
            "policy": EvidenceRequirements(),
        },
    )
    requests = []

    def execute(request):
        requests.append(request)
        return StoreReply(
            operation=request.operation,
            request_sha256=request.request_sha256,
            scope=request.scope,
            build_id=request.build_id,
            semantics_id=request.semantics_id,
            profile=request.profile,
            input_hashes=dict(request.input_hashes),
            effective_limits=request.limits,
            terminal_status="completed",
            complete=True,
            **(
                {
                    "shacl_conforms": True,
                    "shacl_applicable": True,
                    "shacl_meta_validated": True,
                }
                if request.operation == "shacl"
                else {"observed_ask": True}
            ),
        )

    selection = (
        StoreSelection(
            StoreCapabilities(
                operations=frozenset({"shacl", "query"}),
                profiles=frozenset({"asserted"}),
                semantics=frozenset({"rdf-asserted"}),
                build_id="checked-build",
            ),
            value.scope,
            "asserted",
            "rdf-asserted",
            execute,
        )
        if remote
        else None
    )
    saved = []

    async def save(checkpoint):
        saved.append(checkpoint)

    async with scripted_service(
        [
            'Header:\nEntities: [Person: "Alice"]\nSubentries:',
            plan_response(),
            model_response(),
        ]
    ) as service:
        result = await run(
            value,
            RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded, store_selection=selection),
                save,
            ),
        )
    checked = result.checkpoints[-1]
    evidence = checked.check_evidence
    assert result.status == "paused" and evidence is not None
    assert checked.result.check_evidence == evidence
    report = evidence.dataset_report
    assert report is not None and report.shacl.status == "passed"
    assert report.cqs[-1].execution.status == "passed"
    assert report.cqs[-1].comparison.status == "skipped"
    assert report.cqs[-1].observed_ask is True
    assert evidence.evidence_coverage_assessed is False
    assert evidence.warnings and evidence.interpretation_present is False
    recorded = RecordedRun.model_validate_json(
        RecordedRun(prepared=value, checkpoints=result.checkpoints).model_dump_json()
    )
    verified_recorded_results(recorded, REGISTRY)
    wire = RecordedRunView.model_validate_json(recorded.model_dump_json()).model_dump(
        mode="json"
    )
    assert wire["checkpoints"][-1]["calls"] == [
        call.model_dump(mode="json") for call in checked.calls
    ]
    assert wire["checkpoints"][-1]["software"] == (
        checked.software.model_dump(mode="json") if checked.software else None
    )
    assert (
        wire["checkpoints"][-1]["check_evidence"]["dataset_report"]["cqs"][-1][
            "comparison"
        ]["status"]
        == "skipped"
    )
    projection = modelling("datamodel", "model")(
        ModelProposal.model_validate_json(json.dumps(model_response())), checked, value
    )
    assert projection.stages[0].transcript[-1].content
    assert projection.assistant_messages[-1].text == checked.transcript[-1].content
    assert projection.check_evidence == evidence
    if remote:
        assert requests and report.store_evidence
        assert all(
            item.build_id == "checked-build"
            and item.semantics_id == "rdf-asserted"
            and item.profile == "asserted"
            for item in report.store_evidence
        )
        assert report.store_evidence[0].effective_limits == requests[0].limits
    else:
        assert report.store_evidence == ()
    graph = build_provenance(
        value, result.checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    assert (None, DCTERMS.identifier, Literal(report.report_sha256)) in graph
    damaged = checked.model_copy(update={"check_evidence": None})
    with pytest.raises(IntegrityViolation):
        verified_recorded_results(
            recorded.model_copy(
                update={"checkpoints": (*recorded.checkpoints[:-1], damaged)}
            ),
            REGISTRY,
        )
