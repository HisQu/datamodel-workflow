"""An accepted pipeline model is rebuilt into the existing publication protocol."""

import json
from types import SimpleNamespace
import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel.design.proposals import ModelProposal, PlanProposal
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.datamodel.publish.core import check_candidate
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_publication import PipelinePublication
from datamodel_workflow.pipeline.publication_candidate import (
    PublicationReviews,
    build_candidate,
)
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from tests.pipeline.fixtures import model_response, plan_response, prepared
from tests.support.publication import FakeGit, FakeOperations


@pytest.mark.asyncio
async def test_publication_rechecks_exact_pipeline_result_with_reviewed_oracles():
    value = await prepared(REGISTRY)
    model = REGISTRY.codec("model").encode(
        "turtle",
        ModelProposal.model_validate_json(json.dumps(model_response())),
        StageReport(valid=True),
    )
    plan = REGISTRY.codec("plan").encode(
        "plan",
        PlanProposal.model_validate_json(json.dumps(plan_response())),
        StageReport(valid=True),
    )
    candidate = build_candidate(
        value,
        model,
        plan,
        repository="owner/model",
        branch="main",
        expected_head="a" * 40,
        thread_id="thread",
        revision=1,
        reviews=PublicationReviews(
            {"q1": ExpectedAnswer("review:1", ask=True)}, "shapes-review:1"
        ),
    )
    evidence = check_candidate(candidate, bounded_executor=run_bounded)
    assert not evidence.report.blocking
    assert evidence.report.shacl.status == "passed"
    assert all(cq.comparison.status == "passed" for cq in evidence.report.cqs)
    assert candidate.validation.closure_sha256 == value.snapshot.closure_sha256
    assert set(candidate.validation.candidate_owned_paths) == {
        "core.ttl",
        "shapes.ttl",
        "cqs.json",
    }


@pytest.mark.asyncio
async def test_publication_requires_explicit_generated_oracles():
    value = await prepared(REGISTRY)
    model = REGISTRY.codec("model").encode(
        "turtle",
        ModelProposal.model_validate_json(json.dumps(model_response())),
        StageReport(valid=True),
    )
    plan = REGISTRY.codec("plan").encode(
        "plan",
        PlanProposal.model_validate_json(json.dumps(plan_response())),
        StageReport(valid=True),
    )
    with pytest.raises(InvalidRequest) as rejected:
        build_candidate(
            value,
            model,
            plan,
            repository="owner/model",
            branch="main",
            expected_head="a" * 40,
            thread_id="thread",
            revision=1,
            reviews=PublicationReviews({}, "shapes-review:1"),
        )
    assert rejected.value.code == "publication.cq.generated_review_required"


class Collection:
    def __init__(self, rows=()):
        self.rows = list(rows)

    async def find_one(self, query):
        return next(
            (
                row
                for row in self.rows
                if all(row.get(key) == value for key, value in query.items())
            ),
            None,
        )

    async def replace_one(self, query, row, **_options):
        self.rows = [prior for prior in self.rows if prior["_id"] != query["_id"]]
        self.rows.append(row)


class Blobs:
    def __init__(self):
        self.rows = {}

    async def put_blob(self, content):
        address = utf8_sha256(content.decode())
        self.rows[address] = content
        return address

    async def get_blob(self, address):
        return self.rows.get(address)


@pytest.mark.asyncio
async def test_accepted_checkpoint_publication_replays_operation_without_second_commit():
    value = await prepared(REGISTRY)
    model = REGISTRY.codec("model").encode(
        "turtle",
        ModelProposal.model_validate_json(json.dumps(model_response())),
        StageReport(valid=True),
    )
    origin = SavedArtifactOrigin(
        thread_id="thread",
        attempt_id=value.run_id,
        item_id="model-item",
        stage_id="turtle",
        sha256=model.reference.sha256,
        draft_revision=3,
    )
    model = model.model_copy(
        update={"reference": model.reference.model_copy(update={"origin": origin})}
    )
    plan = REGISTRY.codec("plan").encode(
        "plan",
        PlanProposal.model_validate_json(json.dumps(plan_response())),
        StageReport(valid=True),
    )
    database = {
        "accepted_results": Collection(
            [
                {
                    "_id": "accepted",
                    "project_id": value.scope.project_id,
                    "owner_id": value.scope.owner_id,
                    "reference": model.reference.model_dump(mode="json"),
                    "snapshot_sha256": value.snapshot.closure_sha256,
                }
            ]
        ),
        "publication_preparations": Collection(),
    }

    class Store:
        blobs = Blobs()

        async def get(self, *_args):
            return SimpleNamespace(revision=5, branch="main")

        async def prepared_for(self, _thread):
            return value

        async def checkpoints(self, _thread):
            return (
                SimpleNamespace(step_id="plan", result=plan),
                SimpleNamespace(step_id="turtle", result=model),
            )

    store = Store()
    store.database = database

    class Git(FakeGit):
        def commit(self, candidate, files, _time):
            assert files["core.ttl"] == candidate.source_files["core.ttl"]
            assert files["publication/receipt.json"]
            self.commits += 1
            return "c" * 40

    git = Git()
    operations = FakeOperations()
    adapter = PipelinePublication(store, git, operations)
    _candidate, evidence = await adapter.prepare(
        "thread",
        value.scope,
        expected_revision=5,
        draft_item_id="model-item",
        draft_revision=3,
        repository="owner/model",
        expected_head="a" * 40,
        reviews=PublicationReviews(
            {"q1": ExpectedAnswer("review:1", ask=True)}, "shapes-review:1"
        ),
    )
    first = await adapter.publish(
        "thread",
        value.scope,
        evidence.acknowledgement_sha256,
        operation_id="publish-once",
        tag="main_v1.0.0",
        version="1.0.0",
    )
    second = await adapter.publish(
        "thread",
        value.scope,
        evidence.acknowledgement_sha256,
        operation_id="publish-once",
        tag="main_v1.0.0",
        version="1.0.0",
    )
    assert first == second == "c" * 40
    assert git.commits == 1
    database["accepted_results"].rows.clear()
    with pytest.raises(InvalidRequest) as rejected:
        await adapter.publish(
            "thread",
            value.scope,
            evidence.acknowledgement_sha256,
            operation_id="publish-new",
            tag="main_v1.0.1",
            version="1.0.1",
        )
    assert rejected.value.code == "publication.draft.accepted_required"
