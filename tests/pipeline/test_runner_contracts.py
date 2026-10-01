"""One real NER/OPA recipe over one source and the identical batch path."""

import pytest
from rdflib.namespace import PROV, RDF
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.pipeline.batch import BatchPorts, BatchService
from datamodel_workflow.pipeline.kinds.installed import REGISTRY
from datamodel_workflow.pipeline.models import AutomationPolicy, HumanInput
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.registry import StepServices
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from tests.pipeline.fixtures import (
    accept_result,
    model_response,
    plan_response,
    prepared,
    scripted_service,
    source_document,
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
                ProviderExecution(service),
                StepServices(run_bounded, accept=accept_result),
                save,
            )
            paused = await run(value, ports)
            assert paused.status == "paused"
            assert paused.pending_step_id == "review"
            assert len(paused.checkpoints) == 3
            assert paused.checkpoints[-1].calls_used == 3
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
            assert result.checkpoints[-1].calls_used == 3
            assert result.checkpoints[-1].result.reference.kind == "accepted"
            assert all(
                checkpoint.result.report.valid for checkpoint in result.checkpoints
            )
            assert result.checkpoints[-1].result.payload[
                "target"
            ] == result.checkpoints[2].result.reference.model_dump(mode="json")
            graph = build_provenance(value, result.checkpoints, REGISTRY)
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
            REGISTRY, ProviderExecution(service), StepServices(run_bounded), save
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
            REGISTRY, ProviderExecution(service), StepServices(run_bounded), save
        )
        paused = await run(value, ports)
        assert paused.status == "paused"
        changed = paused.checkpoints[0].model_copy(update={"input_sha256": "0" * 64})
        with pytest.raises(IntegrityViolation) as rejected:
            await run(value, ports, resume=(changed,))
        assert rejected.value.code == "integrity_violation"
