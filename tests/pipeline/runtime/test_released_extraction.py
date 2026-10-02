"""A released extraction runs, is dataset-checked on acceptance, and loads for export."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.completion import ClientFacts
from datamodel_workflow.export.projection import accepted_export_package
from datamodel_workflow.pipeline.models import Recipe, RecipeStep, SoftwareRevision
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
from datamodel_workflow.runtime.pipeline_release import PipelineRelease
from datamodel_workflow.validation.datasets import DatasetMember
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


@pytest.mark.asyncio
@pytest.mark.parametrize("rows", [[], [{}, {}]])
async def test_unknown_or_ambiguous_member_authority_stays_absent(rows):
    journal = Mock()
    journal.find.return_value.to_list = AsyncMock(return_value=rows)
    releases = PipelineRelease({"acceptance_operations": journal}, None, run_bounded)
    release = release_fixture(reviewed=True)
    source = extraction_source().document
    prior = DatasetMember("member", "7", source, release.candidate.contract.abox)
    assert (
        await releases.replaced_dataset_member(
            SimpleNamespace(scope=SCOPE), "main", release, prior
        )
        is None
    )
    query = journal.find.call_args.args[0]
    assert query["accepted_extraction.dataset_revision"] == "7"
    assert query["accepted_extraction.source"] == source.model_dump(mode="json")
    assert query["accepted_extraction.release.release_sha256"] == release.release_sha256
    assert query["owner_id"] == SCOPE.owner_id
    assert query["project_id"] == SCOPE.project_id
    assert query["branch"] == "main"
    assert (
        await releases.replaced_dataset_member(
            SimpleNamespace(scope=SCOPE), "main", release, None
        )
        is None
    )
    assert journal.find.call_count == 1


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
    first_receipt = REGISTRY.codec("accepted").decode(done.checkpoints[-1].result)
    assert first_receipt.supersedes is None
    target_result = done.checkpoints[0].result
    replacement_run = await prepared(
        REGISTRY,
        documents=(document,),
        scope=SCOPE,
        recipe=Recipe(
            id="accept-reused-extraction",
            source=SOURCE,
            external_inputs={"extraction": "extraction"},
            steps=(
                RecipeStep(
                    id="review", kind="review", inputs={"target": "external.extraction"}
                ),
                RecipeStep(
                    id="accept",
                    kind="accept",
                    inputs={"target": "external.extraction", "review": "review"},
                ),
            ),
        ),
        bound_inputs={"external.extraction": target_result},
    )
    await store.enqueue(replacement_run, branch="main")
    replacement_thread = await store.get(replacement_run.run_id, SCOPE)
    assert replacement_thread.thread_id != thread.thread_id
    paused = await worker.execute(await store.claim())
    assert paused.pending_step_id == "review"

    async def submit_replacement(step_id, payload):
        current = await store.get(replacement_thread.thread_id, SCOPE)
        await PipelineService(store).human(
            current.thread_id,
            SCOPE,
            current.revision,
            HumanInput(
                step_id=step_id,
                actor_id="alice",
                reason="Reviewed the reused extraction",
                payload=payload,
            ),
        )
        return await worker.execute(await store.claim())

    paused = await submit_replacement("review", {"decision": "accept"})
    assert paused.pending_step_id == "accept"
    replaced = await submit_replacement(
        "accept",
        {
            "operation_id": "replacement-accept",
            "expected_dataset_revision": 1,
            "dataset_review_revision": "review-2",
            "corpus_expectations": {},
        },
    )
    assert replaced.status == "complete"
    assert replaced.checkpoints[-1].calls_used == 0
    receipt = REGISTRY.codec("accepted").decode(replaced.checkpoints[-1].result)
    replacement = PipelineAcceptance(
        disposable_mongo,
        replacement_run,
        branch="main",
        thread_id=replacement_thread.thread_id,
        access=access,
    )
    assert receipt.supersedes.target == first_receipt.target
    assert receipt.supersedes.run_id == run.run_id
    assert receipt.supersedes.operation_id == "extract-accept"
    assert await replacement(target_result, "alice", "replacement-accept") == receipt
    replacement_accepted = await releases.load_accepted(
        SCOPE,
        AcceptedExtractionRef(
            project_id="test",
            branch="main",
            source=document.document,
            accepted_revision=2,
            release_sha256=release.release_sha256,
        ),
    )
    replacement_package = accepted_export_package(replacement_accepted)
    replacement_graph = Graph().parse(
        data=next(
            value.content
            for value in replacement_package.graphs
            if value.descriptor.role == "provenance"
        ),
        format="nt",
    )
    assert (assertion, RDF.type, RDF.Statement) in replacement_graph
    assert set(graph.triples((assertion, None, None))) <= set(replacement_graph)
    assert (assertion, PROV.wasGeneratedBy, action) in replacement_graph
    assert (assertion, PROV.wasDerivedFrom, source) in replacement_graph
    assert (annotation, OA.hasBody, assertion) in replacement_graph
    assert (annotation, OA.hasTarget, target) in replacement_graph
    assert (target, OA.hasSource, source) in replacement_graph
    assert (target, OA.hasSelector, selector) in replacement_graph
    assert set(graph.triples((selector, None, None))) <= set(replacement_graph)
    assert agents <= set(replacement_graph.subjects(RDF.type, PROV.SoftwareAgent))
    assert set(graph.triples((action, PROV.wasAssociatedWith, None))) <= set(
        replacement_graph
    )
    replacement_statuses = {
        replacement_graph.value(node, PROV.wasGeneratedBy)
        for node in replacement_graph.subjects(
            DCTERMS.type, Literal("assertion-status")
        )
        if json.loads(str(replacement_graph.value(node, PROV.value)))["status"]
        == "accepted"
    }
    assert replacement_statuses == {
        activity(Graph(), "test", "review", (replacement_run.run_id, 0, "review")),
        activity(Graph(), "test", "accept", (replacement_run.run_id, 1, "accept")),
    }
    assert {
        replacement_graph.value(node, PROV.wasDerivedFrom)
        for node in replacement_graph.subjects(
            DCTERMS.type, Literal("assertion-status")
        )
    } == {reviewed_target}
    (superseded,) = (
        node
        for node in replacement_graph.subjects(
            DCTERMS.type, Literal("assertion-status")
        )
        if json.loads(str(replacement_graph.value(node, PROV.value)))["status"]
        == "superseded"
    )
    assert json.loads(str(replacement_graph.value(superseded, PROV.value))) == {
        "status": "superseded",
        "target_sha256": target_result.reference.sha256,
        "operation_id": "extract-accept",
        "replaced_by_operation_id": "replacement-accept",
    }
    assert replacement_graph.value(superseded, PROV.wasDerivedFrom) == reviewed_target
    assert replacement_graph.value(superseded, PROV.wasGeneratedBy) == activity(
        Graph(), "test", "accept", (replacement_run.run_id, 1, "accept")
    )
    original_accepted = await releases.load_accepted(
        SCOPE,
        AcceptedExtractionRef(
            project_id="test",
            branch="main",
            source=document.document,
            accepted_revision=1,
            release_sha256=release.release_sha256,
        ),
    )
    assert accepted_export_package(original_accepted) == package
    latest = await disposable_mongo["accepted_results"].find_one(
        {"record_type": "dataset"}
    )
    assert latest["revision"] == 2
    original = await disposable_mongo["acceptance_operations"].find_one(
        {"receipt.operation_id": "extract-accept"}
    )
    assert original["receipt"] == first_receipt.model_dump(mode="json")
    with monkeypatch.context() as patch:
        patch.setattr(
            replacement.accepted,
            "replace_one",
            AsyncMock(return_value=SimpleNamespace(matched_count=0)),
        )
        with pytest.raises(InvalidRequest) as conflict:
            await replacement(target_result, "alice", "losing-accept")
        assert conflict.value.code == "pipeline.accept_revision_conflict"
    after_conflict = await disposable_mongo["accepted_results"].find_one(
        {"record_type": "dataset"}
    )
    assert after_conflict == latest
    assert await disposable_mongo["acceptance_operations"].count_documents({}) == 2
