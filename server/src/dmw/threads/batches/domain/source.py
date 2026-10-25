"""The frozen source of a batch: an ordinary scope or a reviewed plan (W-15)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from dmw.content.public.corpus import SourceScope
from dmw.kernel.reference_texts import ThreadEntryRefText, VersionRefText
from dmw.threads.domain.values import ThreadsModel


class ScopeBatchSource(ThreadsModel):
    kind: Literal["scope"]
    scope: SourceScope


class PlanBatchSource(ThreadsModel):
    kind: Literal["plan"]
    reference: VersionRefText | ThreadEntryRefText


type BatchSource = Annotated[ScopeBatchSource | PlanBatchSource, Field(discriminator="kind")]
