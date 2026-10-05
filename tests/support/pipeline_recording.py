"""Small recording fixtures shared by pipeline transport and runtime tests."""

from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.completion import Usage
from datamodel_workflow.pipeline.models import Checkpoint, SoftwareRevision
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import CheckpointBody
from tests.pipeline.fixtures import (
    Database,
    EX,
    SCOPE,
    SOURCE,
    accept_result,
    model_response,
    plan_response,
    prepared,
    scripted_service,
)
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.models import HumanInput, StepServices
from rdflib.namespace import DCTERMS, PROV, RDF


def _settings() -> ApplicationSettings:
    return ApplicationSettings(
        project={
            "project_id": "project",
            "corpus_id": "corpus",
            "corpus_policy": {"read_user_ids": ["owner"]},
        }
    )


def recorded_context_settings() -> ApplicationSettings:
    source = dict(
        repository=SOURCE.repository,
        ref_type="commit",
        ref_name=SOURCE.commit_sha,
        path=SOURCE.path,
    )
    return ApplicationSettings(
        project={"project_id": SCOPE.project_id, "corpus_id": "corpus"},
        workflow={
            "request_token_budget": 100000,
            "feedback_limit": 0,
            "knowledge": {
                "modules": [
                    {
                        "module_id": "core",
                        "ontology_iri": EX + "ontology",
                        "repository": SOURCE.repository,
                        "path": "core.ttl",
                        "owned_namespaces": [EX],
                    }
                ]
            },
            "modelling": {
                "target_module_id": "core",
                "target_shapes_path": "shapes.ttl",
                "prompt_source": source,
            },
            "extraction": {
                "prompt_source": source,
                "policy": {
                    "scope": "document",
                    "require_shapes": True,
                    "require_reviewed": False,
                    "max_seconds": 4,
                },
            },
        },
    )


async def stored_run(frozen, *, checkpoint=None, configuration=None, database=None):
    database = database if database is not None else Database()
    store = PipelineStore(database)
    thread = await store.enqueue(frozen, branch="main")
    if checkpoint is not None:
        address = await store.blobs.put_blob(checkpoint.model_dump_json().encode())
        thread = await store.append(
            thread,
            CheckpointBody(
                run_id=frozen.run_id,
                ordinal=checkpoint.ordinal,
                item_id=f"{frozen.run_id}:{checkpoint.step_id}",
                payload_sha256=address,
            ),
            actor_id="owner",
        )
    return PipelineRuntime(store, configuration or _settings(), REGISTRY), thread


async def execute_recorded(
    frozen, services, *, database=None, human_inputs=None, execution=None
):
    """Execute through the runner and persist its ordinary checkpoints."""
    runtime, thread = await stored_run(frozen, database=database)

    async def save(value):
        nonlocal thread
        address = await runtime.store.blobs.put_blob(value.model_dump_json().encode())
        thread = await runtime.store.append(
            thread,
            CheckpointBody(
                run_id=value.run_id,
                ordinal=value.ordinal,
                item_id=f"{value.run_id}:{value.step_id}",
                payload_sha256=address,
            ),
            actor_id=value.actor_id,
        )

    ports = RunPorts(
        REGISTRY,
        execution or build_provider_execution(scripted_service([])),
        services,
        save,
        origin=lambda step, sha256: SavedArtifactOrigin(
            thread_id=thread.thread_id,
            attempt_id=frozen.run_id,
            item_id=f"{frozen.run_id}:{step.id}",
            stage_id=step.id,
            sha256=sha256,
        ),
    )
    outcome = await run(frozen, ports, human_inputs=human_inputs)
    return outcome, runtime, thread


def checkpoint(frozen, *, result=None, transcript=(), turns=()) -> Checkpoint:
    report = result.report if result is not None else StageReport(valid=False)
    return Checkpoint(
        run_id=frozen.run_id,
        input_sha256=frozen.input_sha256,
        ordinal=0,
        step_id=frozen.steps[0].id,
        result=result,
        report=report,
        actor_id="owner",
        actor_mode="software",
        created_at="2026-10-02T00:00:00Z",
        transcript=transcript,
        turns=turns,
        usage_by_call=(Usage(input_tokens=7, output_tokens=3),),
        calls_used=2,
        estimated_tokens_used=10,
        elapsed_seconds=1,
    )


def visible(monkeypatch, denied=()):
    seen = []

    async def visibility(_repository, scope, references):
        seen.extend(references)
        return set(references) - set(denied)

    monkeypatch.setattr(CorpusRepository, "visible_references", visibility)
    return seen


SOFTWARE = SoftwareRevision(version="1.1.0", revision="a" * 40, modified=False)


async def completed_run(software=SOFTWARE):
    value = await prepared(REGISTRY)
    async with scripted_service(
        [
            'Header:\nEntities: [Person: "Alice"]\nSubentries:',
            plan_response(),
            model_response(),
        ]
    ) as service:

        async def save(checkpoint):
            return None

        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(run_bounded, accept=accept_result),
            save,
            software=software,
        )
        paused = await run(value, ports)
        human = {
            "review": HumanInput(
                step_id="review",
                actor_id="owner",
                reason="Checked",
                payload={"decision": "accept"},
            ),
            "accept": HumanInput(
                step_id="accept",
                actor_id="owner",
                reason="Accept",
                payload={"operation_id": value.run_id + ":accept"},
            ),
        }
        result = await run(value, ports, resume=paused.checkpoints, human_inputs=human)
    assert result.status == "complete"
    return value, result.checkpoints


def agents(graph):
    return {
        str(graph.value(agent, DCTERMS.identifier)): agent
        for agent in graph.subjects(RDF.type, PROV.SoftwareAgent)
    }


def with_calls(checkpoints, **changes):
    """The same history with changed recorded call facts on every model call."""
    return tuple(
        item.model_copy(
            update={
                "calls": tuple(call.model_copy(update=changes) for call in item.calls)
            }
        )
        for item in checkpoints
    )
