"""A reviewed pilot run is registered once and an approval freezes it into a release."""

from importlib import resources

import pytest

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.release import ScientificReview
from datamodel_workflow.ontology_design.checking import DraftEditScope
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_acceptance import build_result_resolver
from datamodel_workflow.runtime.pipeline_release import ReleasePreparation
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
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


def pilot_recipe():
    """The released extraction steps, ending in a person's review, never acceptance."""
    text = (
        resources.files("datamodel_workflow.generation")
        .joinpath("prompt_sets/extraction_recipe.yaml")
        .read_text(encoding="utf-8")
    )
    head = text[: text.index("- id: verify")]
    return load_recipe(
        head.replace("id: extraction", "id: extraction_pilot", 1)
        + "- id: review\n  kind: review\n  inputs:\n    target: extract\n",
        SOURCE,
    )


async def reviewed_pilot(database, release, decision="accept"):
    await database["extraction_releases"].insert_one(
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
        recipe=pilot_recipe(),
    )
    store = PipelineStore(database)
    await store.enqueue(run, branch="main")

    async def ports(preparation, current, save):
        return RunPorts(
            REGISTRY,
            build_provider_execution(scripted_service([proposal(document)])),
            StepServices(run_bounded),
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
    assert (paused.status, paused.pending_step_id) == ("paused", "review")
    thread = await store.get(run.run_id, SCOPE)
    await PipelineService(store).human(
        thread.thread_id,
        SCOPE,
        thread.revision,
        HumanInput(
            step_id="review",
            actor_id="alice",
            reason="Checked the pilot against the source",
            payload={"decision": decision},
        ),
    )
    done = await worker.execute(await store.claim())
    assert done.status == "complete"
    return thread.thread_id, done.checkpoints[0].result.reference


def preparation(release):
    return ReleasePreparation(
        release.candidate,
        release.publication,
        release.policy_source,
        release.mapping_source,
        release.recipe_source,
    )


async def published(database, release):
    publication = release.publication
    await database["publication_operations"].insert_one(
        {
            "_id": publication.operation_id,
            "owner": SCOPE.owner_id,
            "project": SCOPE.project_id,
            "branch": "main",
            "repository": publication.repository,
            "tag": publication.tag,
            "commit": publication.commit_sha,
            "tag_created": True,
            "latest_updated": True,
        }
    )


REVIEW = ScientificReview(
    decision="approved",
    reviewer_id="alice",
    rationale="The pilot records match their sources.",
    review_revision="release-review-1",
)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_reviewed_pilot_becomes_one_immutable_release(disposable_mongo):
    authority = release_fixture(reviewed=True)
    store = PipelineStore(disposable_mongo)
    _, releases = build_result_resolver(store, REGISTRY, Access(disposable_mongo))
    pilot_thread, result = await reviewed_pilot(disposable_mongo, authority)
    candidate = authority.candidate.candidate_sha256

    with pytest.raises(InvalidRequest) as failure:
        await releases.register_pilot(SCOPE, pilot_thread, "pilot-1", candidate, ())
    assert failure.value.code == "pipeline.pilot_empty"
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(
            SCOPE,
            operation_id="release-1",
            branch="main",
            preparation=preparation(authority),
            pilot_thread_id=pilot_thread,
            pilot_id="pilot-1",
            review=REVIEW,
        )
    assert failure.value.code == "pipeline.release_pilot"

    first = await releases.register_pilot(
        SCOPE, pilot_thread, "pilot-1", candidate, (result,)
    )
    assert (
        await releases.register_pilot(
            SCOPE, pilot_thread, "pilot-1", candidate, (result,)
        )
        == first
    )
    with pytest.raises(InvalidRequest) as failure:
        await releases.register_pilot(
            SCOPE, pilot_thread, "pilot-1", "f" * 64, (result,)
        )
    assert failure.value.code == "pipeline.pilot_conflict"

    approve = {
        "operation_id": "release-1",
        "branch": "main",
        "preparation": preparation(authority),
        "pilot_thread_id": pilot_thread,
        "pilot_id": "pilot-1",
        "review": REVIEW,
    }
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(SCOPE, **approve)
    assert failure.value.code == "pipeline.release_publication"

    await published(disposable_mongo, authority)
    release = await releases.approve_release(SCOPE, **approve)
    (member,) = release.pilot_members
    assert (member.thread_id, member.output_sha256) == (pilot_thread, result.sha256)
    assert member.review_item_id.endswith(":review")
    assert release.review == REVIEW
    assert await releases.load_release(SCOPE, release.release_sha256) == release
    assert await releases.approve_release(SCOPE, **approve) == release
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(
            SCOPE,
            **{**approve, "review": REVIEW.model_copy(update={"rationale": "Other"})},
        )
    assert failure.value.code == "pipeline.release_conflict"
    assert await disposable_mongo["extraction_releases"].count_documents({}) == 2
    # The pilot itself stays a draft: nothing was accepted into a dataset.
    assert await disposable_mongo["accepted_results"].count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_a_rejected_pilot_result_cannot_back_a_release(disposable_mongo):
    authority = release_fixture(reviewed=True)
    store = PipelineStore(disposable_mongo)
    _, releases = build_result_resolver(store, REGISTRY, Access(disposable_mongo))
    pilot_thread, result = await reviewed_pilot(
        disposable_mongo, authority, decision="reject"
    )
    candidate = authority.candidate.candidate_sha256
    await releases.register_pilot(SCOPE, pilot_thread, "pilot-1", candidate, (result,))
    await published(disposable_mongo, authority)
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(
            SCOPE,
            operation_id="release-1",
            branch="main",
            preparation=preparation(authority),
            pilot_thread_id=pilot_thread,
            pilot_id="pilot-1",
            review=REVIEW,
        )
    assert failure.value.code == "pipeline.pilot_review"
    assert await disposable_mongo["extraction_releases"].count_documents({}) == 1
