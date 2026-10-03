"""Authenticated, draft-only HTTP adapter for the shared offline checker."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
from dataclasses import asdict
from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..http_transport.auth_dependencies import get_current_user
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetChange,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    member_fingerprint,
)
from datamodel_workflow.datamodel.validation.identity import digest, report_identity
from .validation_responses import DraftIntegrationResponse, DraftValidationResponse
from datamodel_workflow.http_transport.errors import domain_errors

_CHECK_SLOTS = asyncio.Semaphore(2)


async def _checked_job[CheckResult](job: Callable[[], CheckResult]) -> CheckResult:
    """One capacity and cancellation boundary for both draft check routes."""
    try:
        await asyncio.wait_for(_CHECK_SLOTS.acquire(), timeout=0.25)
    except TimeoutError as exc:
        raise HTTPException(
            status_code=503, detail="validation capacity is busy"
        ) from exc
    running = asyncio.create_task(asyncio.to_thread(job))

    def release_slot(finished: asyncio.Task[CheckResult]) -> None:
        # A disconnected caller no longer awaits the shielded worker. Observe a
        # late failure so asyncio does not report an unhandled task exception.
        if not finished.cancelled():
            finished.exception()
        _CHECK_SLOTS.release()

    running.add_done_callback(release_slot)
    with domain_errors():
        try:
            return await asyncio.shield(running)
        except TimeoutError as exc:
            raise HTTPException(status_code=503, detail="validation timed out") from exc


class RdfPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=300)
    content: str = Field(max_length=2_000_000)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    format: Literal["turtle", "nt"] = "turtle"

    def as_input(self) -> RdfInput:
        return RdfInput(
            self.path, self.content.encode("utf-8"), self.sha256, self.format
        )


class DraftPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["document", "segment", "corpus"] = "document"
    inference: Literal["none"] = "none"
    max_seconds: float = Field(default=5.0, gt=0, le=10)
    max_results: int = Field(default=500, gt=0, le=1000)
    max_triples: int = Field(default=100_000, gt=0, le=100_000)
    require_reviewed: bool = False
    require_shapes: bool = False
    require_robot: bool = False
    version: str = Field(default="wp10-asserted-v1", max_length=100)


class DraftContractPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    closure_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    modules: tuple[RdfPayload, ...] = Field(min_length=1, max_length=32)
    shapes: RdfPayload | None = None
    cqs: tuple[CompetencyQuestion, ...] = Field(default=(), max_length=100)
    policy: DraftPolicy = Field(default_factory=DraftPolicy)
    owned_terms: tuple[str, ...] = Field(default=(), max_length=10_000)
    unconstrained_terms: dict[str, str] = Field(default_factory=dict)
    manifest_json: str | None = Field(default=None, max_length=2_000_000)
    shapes_origin: str | None = None
    shapes_review_revision: str | None = None

    def as_input(self, abox: RdfInput) -> ValidationInput:
        return ValidationInput(
            closure_sha256=self.closure_sha256,
            modules=tuple(item.as_input() for item in self.modules),
            abox=abox,
            shapes=self.shapes.as_input() if self.shapes else None,
            cqs=self.cqs,
            policy=ValidationPolicy(**self.policy.model_dump()),
            owned_terms=self.owned_terms,
            unconstrained_terms=self.unconstrained_terms,
            manifest_json=self.manifest_json.encode("utf-8")
            if self.manifest_json
            else None,
            shapes_origin=self.shapes_origin,
            shapes_review_revision=self.shapes_review_revision,
        )


class DraftValidationRequest(DraftContractPayload):
    abox: RdfPayload

    @model_validator(mode="after")
    def bounded_total_size(self) -> DraftValidationRequest:
        if len(self.model_dump_json().encode("utf-8")) > 4_000_000:
            raise ValueError("draft validation payload exceeds 4 MB")
        return self


class IntegrationContractPayload(DraftContractPayload):
    policy: DraftPolicy = Field(default_factory=lambda: DraftPolicy(scope="corpus"))


class DatasetMemberPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    member_id: str = Field(min_length=1, max_length=120)
    revision: str = Field(min_length=1, max_length=120)
    source: DocumentRef
    rdf: RdfPayload

    def as_member(self) -> DatasetMember:
        return DatasetMember(
            self.member_id,
            self.revision,
            self.source,
            self.rdf.as_input(),
        )


class DatasetSnapshotPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: str = Field(min_length=1, max_length=120)
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    members: tuple[DatasetMemberPayload, ...] = Field(default=(), max_length=500)

    def as_snapshot(self) -> DatasetSnapshot:
        return DatasetSnapshot(
            self.revision,
            self.manifest_sha256,
            tuple(member.as_member() for member in self.members),
        )


class DatasetChangePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["add", "replace", "remove"]
    member_id: str = Field(min_length=1, max_length=120)
    expected_member_sha256: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
    )
    member: DatasetMemberPayload | None = None

    def as_change(self) -> DatasetChange:
        return DatasetChange(
            self.kind,
            self.member_id,
            self.expected_member_sha256,
            self.member.as_member() if self.member else None,
        )


class IntegrationCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: str = Field(min_length=1, max_length=120)
    corpus_id: str = Field(min_length=1, max_length=120)
    contract: IntegrationContractPayload
    snapshot: DatasetSnapshotPayload
    changes: tuple[DatasetChangePayload, ...] = Field(default=(), max_length=500)

    @model_validator(mode="after")
    def bounded_total_size(self) -> IntegrationCheckRequest:
        if len(self.model_dump_json().encode("utf-8")) > 4_000_000:
            raise ValueError("draft integration payload exceeds 4 MB")
        return self


def create_validation_router() -> APIRouter:
    router = APIRouter()

    @router.post(
        "/api/validation/check",
        response_model=DraftValidationResponse,
        response_model_exclude_unset=True,
    )
    async def check_draft(
        payload: DraftValidationRequest,
        current_user: object = Depends(get_current_user),
    ) -> DraftValidationResponse:
        del current_user
        with domain_errors():
            candidate = payload.as_input(payload.abox.as_input())
            report_identity(candidate)
        report = await _checked_job(
            lambda: run_check(candidate, bounded_executor=run_bounded)
        )
        return DraftValidationResponse.model_validate(
            {
                "kind": "draft_validation",
                "source_trust": "client_supplied_unverified",
                "release_eligible": False,
                "report": {**asdict(report), "blocking": report.blocking},
            }
        )

    @router.post(
        "/api/validation/integration/check",
        response_model=DraftIntegrationResponse,
        response_model_exclude_unset=True,
    )
    async def check_integration_draft(
        payload: IntegrationCheckRequest,
        current_user: object = Depends(get_current_user),
    ) -> DraftIntegrationResponse:
        del current_user
        # The composer replaces this placeholder before checking; the HTTP
        # caller has no way to supply a forged union graph.
        base = payload.contract.as_input(
            RdfInput(
                "@draft/integration-input.ttl",
                b"",
                digest(b""),
            )
        )
        with domain_errors():
            report_identity(base)
        checked = await _checked_job(
            lambda: check_dataset(
                base,
                payload.snapshot.as_snapshot(),
                tuple(change.as_change() for change in payload.changes),
                project_id=payload.project_id,
                corpus_id=payload.corpus_id,
                bounded_executor=run_bounded,
            )
        )
        composition = checked.composition
        return DraftIntegrationResponse.model_validate(
            {
                "kind": "draft_integration_validation",
                "source_trust": "client_supplied_unverified",
                "release_eligible": False,
                "composition": {
                    "snapshot_revision": composition.snapshot_revision,
                    "prior_manifest_sha256": composition.prior_manifest_sha256,
                    "manifest_sha256": composition.manifest_sha256,
                    "dataset_sha256": composition.dataset_sha256,
                    "abox": {
                        "path": composition.abox.path,
                        "sha256": composition.abox.sha256,
                        "format": composition.abox.format,
                    },
                    "members": [
                        {
                            "member_id": member.member_id,
                            "revision": member.revision,
                            "source": member.source.model_dump(mode="json"),
                            "rdf_path": member.rdf.path,
                            "rdf_sha256": member.rdf.sha256,
                            "rdf_format": member.rdf.format,
                            "member_sha256": member_fingerprint(member),
                        }
                        for member in composition.members
                    ],
                    "changes": [
                        {
                            "kind": change.kind,
                            "member_id": change.member_id,
                            "expected_member_sha256": change.expected_member_sha256,
                        }
                        for change in composition.changes
                    ],
                },
                "check_sha256": checked.check_sha256,
                "report": {
                    **asdict(checked.report),
                    "blocking": checked.report.blocking,
                },
            }
        )

    return router
