"""A batch's own settings: how many items run at once, what happens at a human step, and
how the items' annotation proposals reach review (workflows.md, As built: batch runs).

The batch owns them (FR-WF-5); its child Threads get the host's Thread settings, which
say which route and profile the agent runs with.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field

from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from dmw.content.public.process import BatchUnit

MAXIMUM_ITEMS_PER_CHANGE_SET = 500


class HumanStepHandling(StrEnum):
    QUEUE = "queue"
    """A human step waits in its child Thread for a participant; the batch goes on with
    other items, and the item finishes once the step is answered."""
    SKIP = "skip"
    """"Review at the end": the batch defers the human steps of its child Threads, and the
    proposals are reviewed as change sets instead. A step that accepts knowledge data waits,
    and takes up the deferred review of its result; so does a step whose output a later
    step requires (`defers_waiting_step`)."""


def defers_waiting_step(  # noqa: PLR0913 - the setting, the unit, and the step's facts by keyword
    handling: HumanStepHandling,
    unit: BatchUnit | None,
    *,
    vita_review_follows: bool,
    reviews_a_result: bool,
    decides_results: bool,
    needed_later: bool,
    handed_on: bool = False,
) -> bool:
    """Whether a batch item's waiting step is deferred ("review at the end"; the draft record
    "A step can be skipped only when no later step needs what it delivers", D3, built
    provisionally, awaiting acceptance). It is written as today's skip.

    `decides_results`: the step accepts knowledge data. It is never deferred: it is where a
    deferred review is taken up, so it waits for its curators, and the item with it.
    `needed_later`: a later step requires what the step delivers (D1). It is never deferred
    either, as a person may not skip it: it waits to be answered or run.
    `handed_on`: an agent or tool step that only a passed-over review's hand-on fills. It
    waits to be run by a person (#100 cut 1b) and is never deferred either.
    `vita_review_follows`: a Workflow step runs the batch and reviews each assembled vita
    after it (E4). Then a unit that holds only whole vitae defers its own review of its
    result (`reviews_a_result`, with the talk the review offers), so one vita takes one
    decision. A producer started on request, or any other input a person gives, still
    waits; so do the reviews of a split vita's parts."""
    if decides_results or needed_later or handed_on:
        return False
    if handling is HumanStepHandling.SKIP:
        return True
    return (
        vita_review_follows
        and reviews_a_result
        and unit is not None
        and all(vita.parts == 1 for vita in unit.vitae)
    )


class PerItemChangeSets(ThreadsModel):
    mode: Literal["per_item"]
    """Each child Thread proposes its annotations as its own change set, as any Thread does."""


class ChunkedChangeSets(ThreadsModel):
    mode: Literal["chunked"]
    """The batch collects the annotation sets its items propose into one change set per
    `items_per_change_set` finished items."""
    items_per_change_set: Annotated[int, Field(ge=1, le=MAXIMUM_ITEMS_PER_CHANGE_SET)]


type ChangeSetGrouping = Annotated[
    PerItemChangeSets | ChunkedChangeSets, Field(discriminator="mode")
]


class BatchSettings(ThreadsModel):
    concurrency: Annotated[int, Field(ge=1)] | None
    """Items whose child Threads run at once; `None`: as many turns as the connector
    reports it can run (`maximum_concurrent_turns`). Never above the server's
    `[threads.batches] maximum_concurrency`."""
    human_steps: HumanStepHandling
    change_sets: ChangeSetGrouping

    def items_per_change_set(self) -> int | None:
        grouping = self.change_sets
        return grouping.items_per_change_set if isinstance(grouping, ChunkedChangeSets) else None
