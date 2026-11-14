"""The frozen source of a batch: an ordinary scope or a reviewed plan (W-15)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import Field

from dmw.content.public.corpus import SourceScope
from dmw.kernel.reference_texts import ThreadEntryRefText, VersionRefText
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.public.process import BatchUnit


class ScopeBatchSource(ThreadsModel):
    kind: Literal["scope"]
    scope: SourceScope


class PlanBatchSource(ThreadsModel):
    kind: Literal["plan"]
    reference: VersionRefText | ThreadEntryRefText


type BatchSource = Annotated[ScopeBatchSource | PlanBatchSource, Field(discriminator="kind")]


def plan_document_count(units: Iterable[BatchUnit]) -> int:
    """How many documents a reviewed plan's units take: their distinct vitae, each a source
    document's version, a vita split into parts counted once."""
    return len({vita.vita for unit in units for vita in unit.vitae})
