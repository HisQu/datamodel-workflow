"""Native conditional promotion capability; DMW never emulates a store transaction."""

from dataclasses import dataclass, replace
from typing import Protocol

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest, IntegrityViolation
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.extraction.release import AcceptedExtraction
from datamodel_workflow.datamodel.design.checks import contract_issues
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetSnapshot,
    DatasetMember,
    DatasetChange,
    DatasetCheck,
    check_dataset,
    member_fingerprint,
)
from .models import ExportCommand, ExportPackage, PromotionIdentity, PromotionReceipt


@dataclass(frozen=True)
class PromotionSnapshot:
    identity: PromotionIdentity
    snapshot: DatasetSnapshot
    complete: bool


@dataclass(frozen=True)
class PromotionRequest:
    identity: PromotionIdentity
    target: DatasetSnapshot
    checked: DatasetCheck
    package: ExportPackage
    request_sha256: str


class NativePromotionPort(Protocol):
    """Backend promises atomic expected-revision enforcement and operation replay.

    prepare returns the same complete frozen snapshot for each operation identity,
    including after a successful promotion whose response was lost. promote must
    atomically install exactly this request or reject stale revision; it must
    reconcile a retry by operation/request identity before testing current revision.
    """

    @property
    def conditional_atomic_promotion(self) -> bool: ...

    @property
    def build_id(self) -> str: ...

    async def prepare(self, identity: PromotionIdentity) -> PromotionSnapshot: ...

    async def promote(self, request: PromotionRequest) -> PromotionReceipt: ...


def promotion_identity(
    command: ExportCommand,
    package: ExportPackage,
    destination_sha256: str,
    port: NativePromotionPort,
) -> PromotionIdentity:
    if (
        port.conditional_atomic_promotion is not True
        or command.expected_target_revision is None
    ):
        raise InvalidRequest(
            "Native conditional promotion and expected target revision required",
            code="export.mode.live_promotion_unavailable",
        )
    return PromotionIdentity(
        operation_id=command.operation_id,
        project_id=command.project_id,
        owner_id=command.owner_id,
        expected_revision=command.expected_target_revision,
        accepted_manifest_sha256=package.manifest_sha256,
        destination_sha256=destination_sha256,
        store_build_id=port.build_id,
    )


def check_promotion(
    accepted: AcceptedExtraction,
    identity: PromotionIdentity,
    reply: PromotionSnapshot,
    bounded_executor: BoundedExecutor,
) -> DatasetCheck:
    if (
        reply.complete is not True
        or reply.identity != identity
        or reply.snapshot.revision != identity.expected_revision
    ):
        raise IntegrityViolation(
            "Native promotion snapshot is incomplete or has different identity"
        )
    member_id = json_sha256((accepted.source.corpus_id, accepted.source.document_id))
    member = DatasetMember(
        member_id, str(accepted.accepted_revision), accepted.source, accepted.abox
    )
    old = next(
        (item for item in reply.snapshot.members if item.member_id == member_id), None
    )
    change = DatasetChange(
        "replace" if old else "add",
        member_id,
        member_fingerprint(old) if old else None,
        member,
    )
    base = replace(
        accepted.validation_contract,
        policy=replace(
            accepted.validation_contract.policy, scope="corpus", require_reviewed=True
        ),
    )
    checked = check_dataset(
        base,
        reply.snapshot,
        (change,),
        project_id=identity.project_id,
        corpus_id=accepted.source.corpus_id,
        bounded_executor=bounded_executor,
    )
    if checked.report.blocking or contract_issues(checked.report):
        raise InvalidRequest(
            "Exact prospective target failed reviewed dataset checks",
            code="export.promotion.target_invalid",
        )
    return checked


def checked_export_record(
    accepted: AcceptedExtraction, checked: DatasetCheck
) -> AcceptedExtraction:
    return replace(
        accepted,
        dataset_manifest_sha256=checked.composition.manifest_sha256,
        dataset_check_sha256=checked.check_sha256,
        dataset_revision=checked.composition.snapshot_revision,
        validation_contract=replace(
            accepted.validation_contract, abox=checked.composition.abox
        ),
    )


def promotion_request(
    identity: PromotionIdentity,
    target: DatasetSnapshot,
    checked: DatasetCheck,
    package: ExportPackage,
) -> PromotionRequest:
    request_sha = json_sha256(
        (
            identity.model_dump(mode="json"),
            target.manifest_sha256,
            checked.composition.dataset_sha256,
            checked.check_sha256,
            package.manifest_sha256,
        )
    )
    return PromotionRequest(identity, target, checked, package, request_sha)


def verify_promotion(request: PromotionRequest, reply: PromotionReceipt) -> None:
    expected = (
        request.identity,
        request.request_sha256,
        request.target.manifest_sha256,
        request.checked.composition.dataset_sha256,
        request.checked.check_sha256,
        request.package.manifest_sha256,
    )
    actual = (
        reply.identity,
        reply.request_sha256,
        reply.target_manifest_sha256,
        reply.dataset_sha256,
        reply.check_sha256,
        reply.export_manifest_sha256,
    )
    if (
        reply.complete is not True
        or actual != expected
        or reply.promoted_revision == request.identity.expected_revision
    ):
        raise IntegrityViolation(
            "Native promotion reply is incomplete or differs from the checked request"
        )
