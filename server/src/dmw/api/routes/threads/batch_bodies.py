"""Request and response bodies of the batch routes (workflows.md, As built: batch runs).

Scopes, batch settings and Thread settings are the modules' own models, so the HTTP shape
is the stored shape.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Final, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, model_validator

from dmw.api.routes.threads.bodies import ClientKey, Title, VersionRefText
from dmw.content.public.corpus import ResolvedScope, SourceScope
from dmw.content.public.process import AboxBatchContent, BatchUnit
from dmw.threads import (
    BatchItemRecord,
    BatchItemState,
    BatchListing,
    BatchSettings,
    BatchSource,
    BatchState,
    BatchView,
    ChunkState,
    HumanStepHandling,
    ItemProblem,
    PauseReason,
    RouteCondition,
    ThreadSettings,
    TurnOutcome,
    UsageSum,
)

PREVIEWED_UNITS: Final = 50
_SCOPES: Final[TypeAdapter[SourceScope]] = TypeAdapter(SourceScope)


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------- requests


class ScopePreviewRequestBody(_Body):
    corpus_version: VersionRefText
    scope: SourceScope


class PlanBatchBody(_Body):
    title: Title
    workflow: VersionRefText
    content_version: VersionRefText
    corpus_version: VersionRefText
    scope: SourceScope | None = None
    source: BatchSource | None = None
    settings: BatchSettings
    thread_settings: ThreadSettings
    """Every child Thread starts with these: route, permission profile, tools."""
    connector_id: str
    """One of your paired connectors: every model call of the batch runs there."""
    client_request_id: ClientKey

    @model_validator(mode="after")
    def one_source(self) -> Self:
        if (self.scope is None) == (self.source is None):
            message = "Choose exactly one scope or source."
            raise ValueError(message)
        return self


class BatchSettingsChangeBody(_Body):
    concurrency: Annotated[int, Field(ge=1)] | None
    human_steps: HumanStepHandling


# ---------------------------------------------------------------- responses


class ScopeUnitBody(_Body):
    reference: str
    document_key: str
    segment_path: str | None


class ScopePreviewBody(_Body):
    unit_count: int
    digest: str
    units: list[ScopeUnitBody]
    """The first units, in reference order."""

    @classmethod
    def of(cls, resolved: ResolvedScope) -> Self:
        return cls(
            unit_count=len(resolved.units),
            digest=resolved.digest,
            units=[
                ScopeUnitBody(
                    reference=unit.reference,
                    document_key=unit.document_key,
                    segment_path=unit.segment_path,
                )
                for unit in resolved.units[:PREVIEWED_UNITS]
            ],
        )


class UsageBody(_Body):
    turns: int
    input_tokens: int | None
    output_tokens: int | None
    cost: dict[str, float]
    """Currency → amount, for the calls that reported a cost."""

    @classmethod
    def of(cls, usage: UsageSum) -> Self:
        return cls(
            turns=usage.turns,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost=dict(usage.cost),
        )


class ProblemBody(_Body):
    code: str
    detail: str
    step_key: str | None

    @classmethod
    def of(cls, problem: ItemProblem | None) -> ProblemBody | None:
        if problem is None:
            return None
        return cls(code=problem.code, detail=problem.detail, step_key=problem.step_key)


class ChunkBody(_Body):
    number: int
    state: ChunkState
    item_count: int
    change_set_id: str | None
    problem: ProblemBody | None


class BatchBody(_Body):
    batch_id: str
    project_id: str
    title: str
    created_by: str
    connector_id: str
    workflow: str
    content_version: str
    corpus_version: str
    scope: dict[str, JsonValue] | None
    plan_reference: str | None
    plan_digest: str | None
    units: tuple[BatchUnit, ...]
    unplannable: list[dict[str, JsonValue]]
    assemblies: tuple[AboxBatchContent, ...]
    scope_digest: str
    unit_count: int
    settings: BatchSettings
    thread_settings: ThreadSettings
    state: BatchState
    pause_reason: PauseReason | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    counts: dict[BatchItemState, int]
    usage: UsageBody
    """Every finished call of every attempt so far."""
    average_item_seconds: float | None
    estimated_remaining_seconds: float | None
    concurrency: int
    """The limit in force: the batch's own, or its connector's capacity, capped."""
    connector_online: bool
    route_condition: RouteCondition
    held: bool
    """No item starts for now: the provider asked to slow down, or the route's budget
    allows no call yet. Items are never failed for it."""
    held_until: datetime | None
    chunks: list[ChunkBody]

    @classmethod
    def of(cls, view: BatchView) -> Self:
        batch = view.batch
        progress = view.progress
        scope = (
            _SCOPES.dump_python(batch.scope, mode="json", by_alias=True)
            if batch.scope is not None
            else None
        )
        return cls(
            batch_id=str(batch.batch_id),
            project_id=str(batch.project_id),
            title=batch.title,
            created_by=str(batch.created_by),
            connector_id=str(batch.connector_id),
            workflow=batch.workflow,
            content_version=batch.content_version,
            corpus_version=batch.corpus_version,
            scope=scope if isinstance(scope, dict) else None,
            plan_reference=batch.plan_source.reference if batch.plan_source else None,
            plan_digest=batch.plan_digest,
            units=batch.plan.units if batch.plan else (),
            unplannable=[vita.model_dump(mode="json") for vita in batch.plan.unplannable]
            if batch.plan
            else [],
            assemblies=batch.assemblies,
            scope_digest=batch.scope_digest,
            unit_count=batch.unit_count,
            settings=batch.settings,
            thread_settings=batch.thread_settings,
            state=batch.state,
            pause_reason=batch.pause_reason,
            created_at=batch.created_at,
            started_at=batch.started_at,
            finished_at=batch.finished_at,
            counts={state: progress.counts.of(state) for state in BatchItemState},
            usage=UsageBody.of(progress.usage),
            average_item_seconds=progress.average_item_seconds,
            estimated_remaining_seconds=progress.estimated_remaining_seconds,
            concurrency=view.concurrency,
            connector_online=view.connector_online,
            route_condition=view.route,
            held=view.held,
            held_until=view.held_until,
            chunks=[
                ChunkBody(
                    number=chunk.number,
                    state=chunk.state,
                    item_count=len(chunk.item_indexes),
                    change_set_id=(
                        str(chunk.change_set_id) if chunk.change_set_id is not None else None
                    ),
                    problem=(
                        ProblemBody(
                            code=chunk.problem.code,
                            detail=chunk.problem.detail,
                            step_key=chunk.problem.step_key,
                        )
                        if chunk.problem is not None
                        else None
                    ),
                )
                for chunk in view.chunks
            ],
        )


class BatchListingBody(_Body):
    batch_id: str
    title: str
    workflow: str
    state: BatchState
    pause_reason: PauseReason | None
    unit_count: int
    document_count: int | None
    """The documents a reviewed plan's units take; `null` for a scope batch."""
    counts: dict[BatchItemState, int]
    created_at: datetime

    @classmethod
    def of(cls, listing: BatchListing) -> Self:
        batch = listing.batch
        return cls(
            batch_id=str(batch.batch_id),
            title=batch.title,
            workflow=batch.workflow,
            state=batch.state,
            pause_reason=batch.pause_reason,
            unit_count=batch.unit_count,
            document_count=batch.document_count,
            counts={state: listing.counts.of(state) for state in BatchItemState},
            created_at=batch.created_at,
        )


class StepTurnBody(_Body):
    step_key: str
    turn_id: str
    outcome: TurnOutcome | None
    """`null` while the turn is open."""
    key: str
    """The call's identity: batch, item, attempt and step."""


class EarlierAttemptBody(_Body):
    attempt: int
    thread_id: str | None
    state: BatchItemState
    problem: ProblemBody | None


class BatchItemBody(_Body):
    plan_unit: BatchUnit | None
    plan_digest: str | None
    heads: tuple[str, ...]
    index: int
    unit: str
    document_key: str
    segment_path: str | None
    state: BatchItemState
    attempt: int
    thread_id: str | None
    problem: ProblemBody | None
    turns: list[StepTurnBody]
    usage: UsageBody
    """This item's calls over every attempt."""
    earlier_attempts: list[EarlierAttemptBody]
    chunk: int | None
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def of(cls, item: BatchItemRecord) -> Self:
        attempt_key = item.attempt_key
        return cls(
            index=item.key.index,
            plan_unit=item.plan_unit,
            plan_digest=item.plan_digest,
            heads=item.heads,
            unit=item.unit,
            document_key=item.document_key,
            segment_path=item.segment_path,
            state=item.state,
            attempt=item.attempt,
            thread_id=str(item.thread_id) if item.thread_id is not None else None,
            problem=ProblemBody.of(item.problem),
            turns=[
                StepTurnBody(
                    step_key=turn.step_key,
                    turn_id=turn.turn_id,
                    outcome=turn.outcome,
                    key=attempt_key.turn_key(turn.step_key)
                    + (f":{item.plan_digest}" if item.plan_digest else ""),
                )
                for turn in item.turns
            ],
            usage=UsageBody.of(item.total_usage),
            earlier_attempts=[
                EarlierAttemptBody(
                    attempt=attempt.attempt,
                    thread_id=str(attempt.thread_id) if attempt.thread_id is not None else None,
                    state=attempt.state,
                    problem=(
                        ProblemBody(
                            code=attempt.problem.code,
                            detail=attempt.problem.detail,
                            step_key=attempt.problem.step_key,
                        )
                        if attempt.problem is not None
                        else None
                    ),
                )
                for attempt in item.earlier_attempts
            ],
            chunk=item.chunk,
            started_at=item.started_at,
            finished_at=item.finished_at,
        )
