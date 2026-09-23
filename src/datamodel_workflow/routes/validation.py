"""Authenticated, draft-only HTTP adapter for the shared offline checker."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..auth import get_current_user
from ..validation import (
    CompetencyQuestion,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
    run_check,
)

_CHECK_SLOTS = asyncio.Semaphore(2)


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


class DraftValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    closure_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    modules: tuple[RdfPayload, ...] = Field(min_length=1, max_length=12)
    abox: RdfPayload
    shapes: RdfPayload | None = None
    cqs: tuple[CompetencyQuestion, ...] = Field(default=(), max_length=100)
    policy: DraftPolicy = Field(default_factory=DraftPolicy)
    owned_terms: tuple[str, ...] = Field(default=(), max_length=10_000)
    unconstrained_terms: dict[str, str] = Field(default_factory=dict)
    manifest_json: str | None = Field(default=None, max_length=2_000_000)
    shapes_origin: str | None = None
    shapes_review_revision: str | None = None

    @model_validator(mode="after")
    def bounded_total_size(self) -> DraftValidationRequest:
        if len(self.model_dump_json()) > 4_000_000:
            raise ValueError(
                "draft validation payload exceeds 4 million JSON characters"
            )
        return self

    def as_input(self) -> ValidationInput:
        return ValidationInput(
            closure_sha256=self.closure_sha256,
            modules=tuple(item.as_input() for item in self.modules),
            abox=self.abox.as_input(),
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


def create_validation_router() -> APIRouter:
    router = APIRouter()

    @router.post("/api/validation/check")
    async def check_draft(
        payload: DraftValidationRequest,
        current_user: object = Depends(get_current_user),
    ) -> dict[str, Any]:
        del current_user
        candidate = payload.as_input()
        try:
            await asyncio.wait_for(_CHECK_SLOTS.acquire(), timeout=0.25)
        except TimeoutError as exc:
            raise HTTPException(
                status_code=503, detail="validation capacity is busy"
            ) from exc
        job = asyncio.create_task(asyncio.to_thread(run_check, candidate))
        job.add_done_callback(lambda _finished: _CHECK_SLOTS.release())
        try:
            report = await asyncio.shield(job)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "kind": "draft_validation",
            "source_trust": "client_supplied_unverified",
            "release_eligible": False,
            "report": {**asdict(report), "blocking": report.blocking},
        }

    return router
