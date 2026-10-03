"""A document proposal and frozen dataset determine one checked acceptance change."""

from dataclasses import dataclass, replace

from pydantic import Field

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.datamodel.design.checks import contract_issues
from datamodel_workflow.rdf.graphs import RdfInput
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetChange,
    DatasetCheck,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    member_fingerprint,
)
from datamodel_workflow.datamodel.validation.models import (
    ExpectedAnswer,
    ValidationInput,
)


class DatasetReview(FrozenModel):
    expected_dataset_revision: int = Field(ge=0)
    dataset_review_revision: str = Field(min_length=1)
    corpus_expectations: dict[str, ExpectedAnswer]


def require_dataset_review_revision(
    review: DatasetReview | None, revision: int
) -> None:
    if review is not None and review.expected_dataset_revision != revision:
        raise InvalidRequest(
            "Accepted dataset changed since review",
            code="pipeline.accept_dataset_conflict",
        )


@dataclass(frozen=True)
class ExtractionDatasetInput:
    contract: ValidationInput
    project_id: str
    source: DocumentRef
    proposal: ExtractionProposal
    snapshot: DatasetSnapshot
    expected_revision: int
    review: DatasetReview | None
    corpus_expectations: dict[str, ExpectedAnswer] | None


@dataclass(frozen=True)
class CheckedExtractionDataset:
    contract: ValidationInput
    member: DatasetMember
    previous: DatasetMember | None
    check: DatasetCheck
    snapshot: DatasetSnapshot


def check_extraction_dataset(
    value: ExtractionDatasetInput,
    *,
    bounded_executor: BoundedExecutor,
) -> CheckedExtractionDataset:
    """Reuse the bounded checker; review authority applies to this exact revision."""
    contract, source, snapshot = value.contract, value.source, value.snapshot
    review = value.review
    require_dataset_review_revision(review, value.expected_revision)
    member_id = json_sha256((source.corpus_id, source.document_id))
    previous = next(
        (member for member in snapshot.members if member.member_id == member_id), None
    )
    member = DatasetMember(
        member_id,
        str(value.expected_revision + 1),
        source,
        RdfInput(
            "extraction.ttl",
            value.proposal.abox.encode(),
            utf8_sha256(value.proposal.abox),
        ),
    )
    change = DatasetChange(
        "replace" if previous else "add",
        member_id,
        member_fingerprint(previous) if previous else None,
        member,
    )
    contract = replace(
        contract, policy=replace(contract.policy, scope="corpus", require_reviewed=True)
    )
    if review is not None or value.corpus_expectations is not None:
        contract = replace(
            contract,
            current_sample_expectations=dict(
                review.corpus_expectations
                if review is not None
                else value.corpus_expectations or {}
            ),
        )
    checked = check_dataset(
        contract,
        snapshot,
        (change,),
        project_id=value.project_id,
        corpus_id=source.corpus_id,
        bounded_executor=bounded_executor,
    )
    if contract_issues(checked.report):
        raise InvalidRequest(
            "Prospective extraction dataset did not pass all checks",
            code="pipeline.accept_dataset",
        )
    next_snapshot = DatasetSnapshot(
        str(value.expected_revision + 1),
        checked.composition.manifest_sha256,
        checked.composition.members,
    )
    return CheckedExtractionDataset(contract, member, previous, checked, next_snapshot)
