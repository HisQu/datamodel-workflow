"""A released extraction runs, is dataset-checked on acceptance, and loads for export."""

import json

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.completion import ClientFacts
from datamodel_workflow.export.projection import accepted_export_package
from datamodel_workflow.pipeline.models import RecipeStep, SoftwareRevision
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.provenance.assertion_evidence import OA
from datamodel_workflow.provenance.recorded_events import (
    document as provenance_document,
)
from datamodel_workflow.provenance.recorded_events import activity
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.release import AcceptedExtractionRef
from datamodel_workflow.ontology_design.checking import DraftEditScope
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_acceptance import (
    PipelineAcceptance,
    build_result_resolver,
)
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.threads.pipeline import PipelineService, PipelineWorker
from tests.pipeline.fixtures import EX, SOURCE, prepared, scripted_service
from tests.support.extraction import extraction_source
from tests.support.extraction_release import (
    ReleaseAccess as Access,
    extraction_proposal as proposal,
    release_fixture,
)

pytest_plugins = ("tests.support.mongo",)
SCOPE = ThreadScope(project_id="test", owner_id="alice")


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("reviewed", [True, False])
async def test_released_extraction_accepts_into_the_dataset_and_loads_for_export(
    disposable_mongo, reviewed, monkeypatch
):
    release = release_fixture(reviewed=reviewed)
    await disposable_mongo["extraction_releases"].insert_one(
        {
            "_id": release.release_sha256,
            "release_sha256": release.release_sha256,
            "result_sha256": json_sha256(release.model_dump(mode="json")),
            "project_id": release.project_id,
            "owner_id": release.owner_id,
            "branch": release.branch,
            "envelope": release.model_dump_json(),
        }
    )
    document = extraction_source()
    recipe = bundled_recipe("extraction", SOURCE)
    recipe = recipe.model_copy(
        update={
            "steps": (
                *recipe.steps[:-1],
                RecipeStep(id="review", kind="review", inputs={"target": "extract"}),
                recipe.steps[-1].model_copy(
                    update={"inputs": {**recipe.steps[-1].inputs, "review": "review"}}
                ),
            )
        }
    )
    run = await prepared(
        REGISTRY,
        "extraction",
        documents=(document,),
        bound_inputs={
            "external.model": REGISTRY.codec("release").encode(
                "release", release, StageReport(valid=True)
            )
        },
        context=OntologyContext(
            base=release.candidate.contract,
            edit=DraftEditScope(target_module_path="core.ttl", owned_namespaces=(EX,)),
            target_module_id="core",
        ),
        scope=SCOPE,
        recipe=recipe,
    )
    store = PipelineStore(disposable_mongo)
    access = Access(disposable_mongo)
    await store.enqueue(run, branch="main")

    async def ports(preparation, current, save):
        results, _ = build_result_resolver(store, REGISTRY, access)
        execution = build_provider_execution(scripted_service([proposal(document)]))
        complete = execution.service.complete

        async def observed_complete(request):
            response = await complete(request)
            return response.model_copy(
                update={
                    "provider_model": "observed-model-v2",
                    "runtime_facts": ClientFacts(
                        adapter_id="synthetic-test", gta_version="fixture-gta-version"
                    ),
                }
            )

        monkeypatch.setattr(execution.service, "complete", observed_complete)
        return RunPorts(
            REGISTRY,
            execution,
            StepServices(
                run_bounded,
                result_check=results.checker(preparation.scope),
                accept=PipelineAcceptance(
                    disposable_mongo,
                    preparation,
                    branch="main",
                    thread_id=current.thread_id,
                    access=access,
                ),
            ),
            save,
            origin=lambda step, sha256: SavedArtifactOrigin(
                thread_id=current.thread_id,
                attempt_id=preparation.run_id,
                item_id=f"{preparation.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha256,
                draft_revision=[item.id for item in preparation.steps].index(step.id)
                + 1,
            ),
            software=SoftwareRevision(
                version="fixture-dmw-version", revision="d" * 40, modified=False
            ),
        )

    worker = PipelineWorker(store, ports)
    paused = await worker.execute(await store.claim())
    assert (paused.status, paused.pending_step_id) == ("paused", "review")
    assert paused.checkpoints[1].result.payload["status"] == "passed"
    thread = await store.get(run.run_id, SCOPE)
    await PipelineService(store).human(
        thread.thread_id,
        SCOPE,
        thread.revision,
        HumanInput(
            step_id="review",
            actor_id="alice",
            reason="Checked exact source evidence",
            payload={"decision": "accept"},
        ),
    )
    paused = await worker.execute(await store.claim())
    assert (paused.status, paused.pending_step_id) == ("paused", "accept")
    thread = await store.get(run.run_id, SCOPE)
    await PipelineService(store).human(
        thread.thread_id,
        SCOPE,
        thread.revision,
        HumanInput(
            step_id="accept",
            actor_id="alice",
            reason="Reviewed the released extraction",
            payload={
                "operation_id": "extract-accept",
                "expected_dataset_revision": 0,
                "dataset_review_revision": "review-1",
                "corpus_expectations": {},
            },
        ),
    )
    if not reviewed:
        with pytest.raises(InvalidRequest) as failure:
            await worker.execute(await store.claim())
        assert failure.value.code == "pipeline.accept_dataset"
        assert await disposable_mongo["acceptance_operations"].count_documents({}) == 0
        assert await disposable_mongo["accepted_results"].count_documents({}) == 0
        return
    done = await worker.execute(await store.claim())
    assert done.status == "complete"
    assert done.checkpoints[-1].calls_used == 1
    _, releases = build_result_resolver(store, REGISTRY, access)
    accepted = await releases.load_accepted(
        SCOPE,
        AcceptedExtractionRef(
            project_id="test",
            branch="main",
            source=document.document,
            accepted_revision=1,
            release_sha256=release.release_sha256,
        ),
    )
    assert accepted.release == release
    assert accepted.operation_id == "extract-accept"
    package = accepted_export_package(accepted)
    provenance = next(
        value for value in package.graphs if value.descriptor.role == "provenance"
    )
    graph = Graph().parse(data=provenance.content, format="nt")
    (assertion,) = graph.subjects(RDF.type, RDF.Statement)
    assert (assertion, RDF.subject, URIRef(EX + "alice")) in graph
    assert (assertion, RDF.predicate, RDF.type) in graph
    assert (assertion, RDF.object, URIRef(EX + "Person")) in graph
    source = provenance_document(Graph(), "test", document.document)
    assert (assertion, PROV.wasDerivedFrom, source) in graph
    (action,) = graph.objects(assertion, PROV.wasGeneratedBy)
    assert (action, PROV.used, source) in graph
    (annotation,) = graph.subjects(OA.hasBody, assertion)
    assert (annotation, PROV.wasGeneratedBy, action) in graph
    (target,) = graph.objects(annotation, OA.hasTarget)
    assert (target, OA.hasSource, source) in graph
    (selector,) = graph.objects(target, OA.hasSelector)
    assert (selector, RDF.type, OA.TextPositionSelector) in graph
    assert int(graph.value(selector, OA.start)) == 0
    assert int(graph.value(selector, OA.end)) == len(document.text)
    statuses = list(graph.subjects(DCTERMS.type, Literal("assertion-status")))
    assert len(statuses) == 2  # Both the review and the acceptance remain recorded.
    assert all(
        json.loads(str(graph.value(node, PROV.value)))["status"] == "accepted"
        for node in statuses
    )
    assert {graph.value(node, PROV.wasGeneratedBy) for node in statuses} == {
        activity(Graph(), "test", "review", (run.run_id, 2, "review")),
        activity(Graph(), "test", "accept", (run.run_id, 3, "accept")),
    }
    reviewed_targets = {graph.value(node, PROV.wasDerivedFrom) for node in statuses}
    assert len(reviewed_targets) == 1 and None not in reviewed_targets
    (reviewed_target,) = reviewed_targets
    assert (assertion, PROV.wasDerivedFrom, reviewed_target) in graph
    agents = set(graph.subjects(RDF.type, PROV.SoftwareAgent))
    labels = {str(graph.value(agent, DCTERMS.identifier)) for agent in agents}
    assert "DMW fixture-dmw-version (dddddddddddd)" in labels
    assert "test observed-model-v2 (api)" in labels
    # Rebuilding historical authority must not consult the running process's build
    # or the current provider configuration.
    monkeypatch.setenv("DMW_REVISION", "e" * 40)
    monkeypatch.setenv("GTA_MODEL", "changed-current-model")
    monkeypatch.setattr(
        "datamodel_workflow.runtime.software_revision.observed_software_revision",
        lambda: SoftwareRevision(version="changed-current-version", revision="e" * 40),
    )
    again = await releases.load_accepted(
        SCOPE,
        AcceptedExtractionRef(
            project_id="test",
            branch="main",
            source=document.document,
            accepted_revision=1,
            release_sha256=release.release_sha256,
        ),
    )
    assert again.provenance == accepted.provenance
    assert accepted_export_package(again) == package
    dataset = await disposable_mongo["accepted_results"].find_one(
        {"record_type": "dataset"}
    )
    assert dataset["revision"] == 1
