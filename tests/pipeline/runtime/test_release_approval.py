"""Real persistence freezes reviewed unreleased pilots into one immutable release."""

import asyncio
import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.release import ScientificReview
from tests.support.pilot import pilot

pytest_plugins = ("tests.support.mongo",)
SCOPE = ThreadScope(project_id="test", owner_id="alice")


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
    releases, _database, scope, run, result, authority = await pilot(
        database=disposable_mongo, published=False
    )
    assert scope == SCOPE
    pilot_thread = run.run_id
    candidate = authority.candidate.candidate_sha256

    with pytest.raises(InvalidRequest) as failure:
        await releases.register_pilot(SCOPE, pilot_thread, "pilot-1", candidate, ())
    assert failure.value.code == "pipeline.pilot_empty"
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(
            SCOPE,
            operation_id="release-1",
            branch="main",
            preparation=authority,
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
        "preparation": authority,
        "pilot_thread_id": pilot_thread,
        "pilot_id": "pilot-1",
        "review": REVIEW,
    }
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(SCOPE, **approve)
    assert failure.value.code == "pipeline.release_publication"

    await published(disposable_mongo, authority)
    first, second = await asyncio.gather(
        releases.approve_release(SCOPE, **approve),
        releases.approve_release(SCOPE, **approve),
    )
    assert first == second
    release = first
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
    assert await disposable_mongo["extraction_releases"].count_documents({}) == 1
    # The pilot itself stays a draft: nothing was accepted into a dataset.
    assert await disposable_mongo["accepted_results"].count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_a_rejected_pilot_result_cannot_back_a_release(disposable_mongo):
    releases, _database, scope, run, result, authority = await pilot(
        database=disposable_mongo, published=False, decision="reject"
    )
    assert scope == SCOPE
    pilot_thread = run.run_id
    candidate = authority.candidate.candidate_sha256
    await releases.register_pilot(SCOPE, pilot_thread, "pilot-1", candidate, (result,))
    await published(disposable_mongo, authority)
    with pytest.raises(InvalidRequest) as failure:
        await releases.approve_release(
            SCOPE,
            operation_id="release-1",
            branch="main",
            preparation=authority,
            pilot_thread_id=pilot_thread,
            pilot_id="pilot-1",
            review=REVIEW,
        )
    assert failure.value.code == "pipeline.pilot_review"
    assert await disposable_mongo["extraction_releases"].count_documents({}) == 0
