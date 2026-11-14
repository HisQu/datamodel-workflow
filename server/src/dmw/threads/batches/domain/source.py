"""The frozen source of a batch: an ordinary scope or a reviewed plan (W-15)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field

from dmw.content.public.corpus import SourceScope
from dmw.kernel.reference_texts import ThreadEntryRefText, VersionRefText
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from dmw.content.public.process import BatchPlanContent


class ScopeBatchSource(ThreadsModel):
    kind: Literal["scope"]
    scope: SourceScope


class PlanBatchSource(ThreadsModel):
    kind: Literal["plan"]
    reference: VersionRefText | ThreadEntryRefText


type BatchSource = Annotated[ScopeBatchSource | PlanBatchSource, Field(discriminator="kind")]


def plan_document_count(plan: BatchPlanContent | None) -> int | None:
    """How many documents a reviewed plan's units take: its distinct vitae, each a source
    document's version, a vita split into parts counted once. None without a plan: a scope
    batch's record holds its scope, not the documents its units resolved to."""
    if plan is None:
        return None
    return len({vita.vita for unit in plan.units for vita in unit.vitae})
