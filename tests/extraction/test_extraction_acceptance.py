"""Dataset acceptance keeps reviewed authority and document replacement together."""

import json

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.extraction.acceptance import (
    DatasetReview,
    ExtractionDatasetInput,
    check_extraction_dataset,
)
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetSnapshot,
    dataset_manifest_sha256,
)
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from tests.support.extraction import extraction_source
from tests.support.extraction_release import extraction_proposal, release_fixture


def check(*, snapshot=None, revision=0, review=None, expectations=None, reviewed=True):
    source = extraction_source()
    return check_extraction_dataset(
        ExtractionDatasetInput(
            contract=release_fixture(reviewed=reviewed).candidate.contract,
            project_id=source.document.project_id,
            source=source.document,
            proposal=ExtractionProposal.model_validate_json(
                json.dumps(extraction_proposal(source))
            ),
            snapshot=snapshot or DatasetSnapshot("0", dataset_manifest_sha256(()), ()),
            expected_revision=revision,
            review=review,
            corpus_expectations=expectations,
        ),
        bounded_executor=run_bounded,
    )


def test_acceptance_adds_then_replaces_one_document_with_exact_member_authority():
    first = check()
    assert first.previous is None
    second = check(snapshot=first.snapshot, revision=1)
    assert second.previous == first.member
    assert second.snapshot.members == (second.member,)
    assert second.member.revision == second.snapshot.revision == "2"
    assert second.contract.policy.scope == "corpus"
    assert second.contract.policy.require_reviewed


def test_stale_review_rejects_the_dataset_revision():
    review = DatasetReview(
        expected_dataset_revision=1,
        dataset_review_revision="review-1",
        corpus_expectations={},
    )
    with pytest.raises(InvalidRequest) as failure:
        check(review=review)
    assert failure.value.code == "pipeline.accept_dataset_conflict"


def test_review_expectations_take_precedence_and_unreviewed_checks_block():
    answer = ExpectedAnswer("review-1", ask=True)
    review = DatasetReview(
        expected_dataset_revision=0,
        dataset_review_revision="review-1",
        corpus_expectations={},
    )
    checked = check(
        review=review, expectations={"people": ExpectedAnswer("other", ask=False)}
    )
    assert checked.contract.current_sample_expectations == {}
    assert check(expectations={}).contract.current_sample_expectations == {}
    with pytest.raises(InvalidRequest) as failure:
        check(expectations={"people": answer})
    assert failure.value.code == "pipeline.accept_dataset"
    with pytest.raises(InvalidRequest) as failure:
        check(reviewed=False)
    assert failure.value.code == "pipeline.accept_dataset"
