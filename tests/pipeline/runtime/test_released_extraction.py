"""A released extraction runs, is dataset-checked on acceptance, and loads for export."""

import pytest

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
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
from tests.pipeline.fixtures import EX, prepared, scripted_service
from tests.support.extraction import extraction_source
from tests.support.extraction_release import release_fixture

pytest_plugins = ("tests.support.mongo",)
SCOPE = ThreadScope(project_id="test", owner_id="alice")


class Access:
    settings = None

    def __init__(self, database):
        self.database = database

    async def require_frozen_sources(self, owner_id, references):
        assert owner_id == SCOPE.owner_id


def proposal(document):
    return {
        "summary": "The exact source states a person",
        "abox": f"<{EX}alice> a <{EX}Person> .",
        "evidence": [
            {
                "subject_iri": EX + "alice",
                "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                "object": {"kind": "uri", "value": EX + "Person"},
                "source_id": document.source_id,
                "segment_id": "whole",
                "start": 0,
                "end": len(document.text),
                "quote": document.text,
                "basis": "explicit",
            }
        ],
    }


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("reviewed", [True, False])
async def test_released_extraction_accepts_into_the_dataset_and_loads_for_export(
    disposable_mongo, reviewed
):
    release = release_fixture(reviewed=reviewed)
    await disposable_mongo["extraction_releases"].insert_one(
        {
            "_id": release.release_sha256,
            "release_sha256": release.release_sha256,
            "project_id": release.project_id,
            "owner_id": release.owner_id,
            "branch": release.branch,
            "envelope": release.model_dump_json(),
        }
    )
    document = extraction_source()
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
    )
    store = PipelineStore(disposable_mongo)
    access = Access(disposable_mongo)
    await store.enqueue(run, branch="main")

    async def ports(preparation, current, save):
        results, _ = build_result_resolver(store, REGISTRY, access)
        return RunPorts(
            REGISTRY,
            build_provider_execution(scripted_service([proposal(document)])),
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
        )

    worker = PipelineWorker(store, ports)
    paused = await worker.execute(await store.claim())
    assert (paused.status, paused.pending_step_id) == ("paused", "accept")
    assert paused.checkpoints[1].result.payload["status"] == "passed"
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
    assert b"prov" in accepted.provenance.content.lower()
    dataset = await disposable_mongo["accepted_results"].find_one(
        {"record_type": "dataset"}
    )
    assert dataset["revision"] == 1
