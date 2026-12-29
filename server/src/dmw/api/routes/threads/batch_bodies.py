"""Request and response bodies of the batch routes (workflows.md, As built: batch runs).

Scopes, batch settings and Thread settings are the modules' own models, so the HTTP shape
is the stored shape.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, model_validator

from dmw.api.routes.threads.bodies import ClientKey, Title, VersionRefText
from dmw.content.public.corpus import ResolvedScope, SourceScope
from dmw.content.public.process import AboxBatchContent, BatchUnit
from dmw.data import BulkDecisionRefusal
from dmw.threads import RecordedProblem, StartRoutes, ThreadSettings, TurnOutcome
from dmw.threads.public.batches import (
    BatchItemRecord,
    BatchItemState,
    BatchListing,
    BatchSettings,
    BatchSource,
    BatchState,
    BatchView,
    BulkOutcome,
    BulkStepRefusal,
    ChunkState,
    HumanStepHandling,
    ItemProblem,
    PauseReason,
    ProjectBatches,
    RouteCondition,
    UsageSum,
    WaitingAcceptances,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

PREVIEWED_UNITS: Final = 50
_SCOPES: Final[TypeAdapter[SourceScope]] = TypeAdapter(SourceScope)


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------- requests


class ScopePreviewRequestBody(_Body):
    corpus_version: VersionRefText
    scope: SourceScope
    workflow: VersionRefText | None = None
    """With `content_version`: the Workflow the batch would run, to ask whether it takes
    each unit as its Run's subject."""
    content_version: VersionRefText | None = None

    @model_validator(mode="after")
    def workflow_with_its_content(self) -> Self:
        if (self.workflow is None) != (self.content_version is None):
            message = "Name both the Workflow and its content version, or neither."
            raise ValueError(message)
        return self


class PlanBatchBody(_Body):
    title: Title
    workflow: VersionRefText
    content_version: VersionRefText
    corpus_version: VersionRefText
    scope: SourceScope | None = None
    source: BatchSource | None = None
    settings: BatchSettings
    thread_settings: ThreadSettings | None = None
    """Every child Thread starts with these: route, permission profile, tools. None takes a
    start's defaults, as a Run's preparation without a vetted Run has no others."""
    routes: StartRoutes | None = None
    """The LLM routes the preparation chose, over `thread_settings` or the defaults (F106)."""
    input_values: dict[str, JsonValue] = Field(default_factory=dict)
    """Values for the Workflow's inputs, by exposed name: every child Run starts with them."""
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
    workflow_takes_units: bool | None
    """Whether the Workflow asked about takes each unit as its Run's subject, as planning
    the batch requires; `None` when none was asked about."""

    @classmethod
    def of(cls, resolved: ResolvedScope, *, workflow_takes_units: bool | None) -> Self:
        return cls(
            workflow_takes_units=workflow_takes_units,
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


class ChunkBody(_Body):
    number: int
    state: ChunkState
    item_count: int
    change_set_id: str | None
    problem: RecordedProblem | None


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
                    problem=chunk.problem,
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
    created_by: str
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
            document_count=listing.document_count,
            counts={state: listing.counts.of(state) for state in BatchItemState},
            created_by=str(batch.created_by),
            created_at=batch.created_at,
        )


class OwnBatchesBody(_Body):
    """How many of the reader's own unfinished batches, listed or not, have a Run that waits for
    a person, are paused, are running; one may count twice."""

    waiting_for_human: int
    paused: int
    running: int


class ProjectBatchesBody(_Body):
    total: int
    """All the batches of several documents the reader reads in the project."""
    own: OwnBatchesBody
    unfinished: list[BatchListingBody]
    """Planned, running or paused; none on a later page (`before`)."""
    finished: list[BatchListingBody]
    older: dict[Literal["unfinished", "finished"], bool]
    """Whether a group has more after the last one listed."""
    restarted: bool
    """`before` was deleted or retried since: these finished ones are the newest again and
    replace the pages read."""

    @classmethod
    def of(cls, listed: ProjectBatches) -> Self:
        return cls(
            total=listed.total,
            own=OwnBatchesBody(
                waiting_for_human=listed.own_waiting_for_human,
                paused=listed.own_paused,
                running=listed.own_running,
            ),
            unfinished=[*map(BatchListingBody.of, listed.unfinished)],
            finished=[*map(BatchListingBody.of, listed.finished)],
            older={"unfinished": listed.more_unfinished, "finished": listed.more_finished},
            restarted=listed.restarted,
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
    problem: ItemProblem | None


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
    problem: ItemProblem | None
    """Whole, with the step it is about (NFR-5, M1)."""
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
            problem=item.problem,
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
                    problem=attempt.problem,
                )
                for attempt in item.earlier_attempts
            ],
            chunk=item.chunk,
            started_at=item.started_at,
            finished_at=item.finished_at,
        )


class WaitingAcceptanceBody(_Body):
    """One result waiting at its acceptance step in an item's Run (#100, #180)."""

    thread_id: str
    request_entry: int = Field(description="The step's request, which its answer names.")
    document_key: str
    segment_path: str | None
    statements: int | None = Field(description="Its statements; `None` for annotations.")
    comment_required: bool = Field(description="Its review asks for a comment.")
    bulk_refusal: BulkDecisionRefusal | BulkStepRefusal | None = Field(
        description="Why it stays open, to be decided on its own (a refusal code); `null`: it "
        "may be decided together with others."
    )


class BatchAcceptancesBody(_Body):
    """A batch's results waiting at their acceptance steps, as the caller may decide them."""

    results: list[WaitingAcceptanceBody]
    waiting_elsewhere: int = Field(description="Items whose Runs wait for a person elsewhere.")

    @classmethod
    def of(cls, waiting: WaitingAcceptances, items: Sequence[BatchItemRecord]) -> Self:
        by_thread = {item.thread_id: item for item in items}
        results = []
        for result in waiting.results:
            item = by_thread[result.thread_id]
            data = result.record.facts.instance_data
            results.append(
                WaitingAcceptanceBody(
                    thread_id=str(result.thread_id),
                    request_entry=result.request_entry,
                    document_key=item.document_key,
                    segment_path=item.segment_path,
                    statements=len(data.statements) if data is not None else None,
                    comment_required=result.comment_required,
                    bulk_refusal=result.refusal,
                )
            )
        return cls(results=results, waiting_elsewhere=waiting.waiting_elsewhere)


class ChosenAcceptanceBody(_Body):
    thread_id: str
    request_entry: int


class DecideTogetherBody(_Body):
    """One decision given to the chosen waiting results together (#100): each result's own
    acceptance step gets it. A retry sends the same `client_request_id`."""

    choice: Literal["accept", "reject"]
    comment: str | None = None
    results: list[ChosenAcceptanceBody] = Field(min_length=2)
    client_request_id: ClientKey


class LeftOpenBody(_Body):
    thread_id: str
    request_entry: int
    code: str = Field(description="The refusal's error code.")
    refusal: BulkDecisionRefusal | None = Field(
        description="Module D's bulk refusal, where the result changed since it was checked."
    )
    detail: str


class BulkOutcomeBody(_Body):
    decided: int
    left_open: list[LeftOpenBody]

    @classmethod
    def of(cls, outcome: BulkOutcome) -> Self:
        return cls(
            decided=outcome.decided,
            left_open=[
                LeftOpenBody(
                    thread_id=str(left.chosen.thread_id),
                    request_entry=left.chosen.request_entry,
                    code=left.refusal.code.identifier,
                    refusal=_bulk_refusal(left.refusal.details.get("refusal")),
                    detail=left.refusal.message,
                )
                for left in outcome.left_open
            ],
        )


def _bulk_refusal(value: JsonValue) -> BulkDecisionRefusal | None:
    """Module D's bulk refusal a left-open answer names, if it names one."""
    return (
        BulkDecisionRefusal(value)
        if isinstance(value, str) and value in BulkDecisionRefusal
        else None
    )
