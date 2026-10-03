"""Publication assembly owns exact heads, reviewed answers and frozen bytes."""

import json

import pytest
import pytest_asyncio
from pydantic import TypeAdapter

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.design.proposals import ModelProposal, PlanProposal
from datamodel_workflow.pipeline.publication_candidate import (
    PublicationReviews,
    build_candidate,
)
from datamodel_workflow.datamodel.publish.core import PublicationCandidate
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from tests.pipeline.fixtures import model_response, plan_response, prepared


@pytest_asyncio.fixture
async def publication():
    frozen = await prepared(REGISTRY)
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
    return {
        "prepared": frozen,
        "model_result": model,
        "plan_result": plan,
        "repository": "owner/model",
        "branch": "main",
        "expected_head": "a" * 40,
        "thread_id": "thread",
        "revision": 3,
        "reviews": PublicationReviews(
            {"q1": ExpectedAnswer("review:1", ask=True)}, "shapes-review:1"
        ),
    }


@pytest.mark.asyncio
async def test_candidate_assembly_is_deterministic_and_keeps_input_records(publication):
    before = tuple(
        publication[key].model_dump_json()
        for key in ("prepared", "model_result", "plan_result")
    )
    first = build_candidate(**publication)
    second = build_candidate(**publication)
    codec = TypeAdapter(PublicationCandidate)
    assert codec.dump_json(first) == codec.dump_json(second)
    assert (
        tuple(
            publication[key].model_dump_json()
            for key in ("prepared", "model_result", "plan_result")
        )
        == before
    )
    assert first.repository == publication["repository"]
    assert first.expected_head == publication["expected_head"]
    assert first.draft_revision == publication["revision"]
    assert first.validation.shapes_review_revision == "shapes-review:1"
    assert (
        first.validation.cqs[-1].expected == publication["reviews"].reviewed_cqs["q1"]
    )
    assert all(
        answer.reviewed_revision == "review:1"
        for answer in first.validation.current_sample_expectations.values()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value", [("repository", "other/model"), ("expected_head", "b" * 40)]
)
async def test_candidate_requires_exact_owned_repository_and_head(
    publication, field, value
):
    with pytest.raises(InvalidRequest) as rejected:
        build_candidate(**{**publication, field: value})
    assert rejected.value.code == "publication.target.module_ownership_mismatch"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "review,code",
    [
        (PublicationReviews({}, "shape:1"), "publication.cq.generated_review_required"),
        (
            PublicationReviews(
                {
                    "q1": ExpectedAnswer("review:1", ask=True),
                    "unknown": ExpectedAnswer("review:1", ask=False),
                },
                "shape:1",
            ),
            "publication.cq.generated_review_required",
        ),
        (
            PublicationReviews(
                {"q1": ExpectedAnswer("review:1", ask=True)},
                "shape:1",
                reviewed_current_cqs={"unknown": ExpectedAnswer("review:1", ask=True)},
            ),
            "publication.cq.current_review_ids_mismatch",
        ),
        (
            PublicationReviews(
                {"q1": ExpectedAnswer("review:1", ask=True)},
                "shape:1",
                reviewed_fixtures={"unknown": {}},
            ),
            "publication.fixture.unknown_review",
        ),
    ],
)
async def test_candidate_rejects_missing_or_unrelated_review_oracles(
    publication, review, code
):
    with pytest.raises(InvalidRequest) as rejected:
        build_candidate(**{**publication, "reviews": review})
    assert rejected.value.code == code


@pytest.mark.asyncio
async def test_candidate_rejects_unchecked_result(publication):
    model = publication["model_result"].model_copy(
        update={"report": StageReport(valid=False)}
    )
    with pytest.raises(IntegrityViolation, match="checked frozen snapshot"):
        build_candidate(**{**publication, "model_result": model})
