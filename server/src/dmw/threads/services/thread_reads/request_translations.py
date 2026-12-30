"""Person-step requests recorded before they recorded their own translations (W-22, T-1b),
served with them: from the exact pinned definition each request names, read once per pinned
version. A pinned version never changes, so what was read holds for the process's life.

A request always names the step the Run's Workflow had under its key at that entry, so only that
step is read, resolved as the Run resolved it (`OutlineReader.path_outline`): a library the
project pinned then still counts. Any other version is not opened, and its request is served as
it was recorded, whatever the version names."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import HumanStepDefinition
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.preparation.turn_inputs import request_translations

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import RequestTranslation, ThreadEntry
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext


@final
class RequestTranslationFill:
    __slots__ = ("_context", "_read")

    def __init__(self, context: ServiceContext) -> None:
        self._context = context
        self._read: dict[str, dict[str, RequestTranslation] | None] = {}

    async def filled(
        self, thread: ThreadRecord, entries: Sequence[ThreadEntry]
    ) -> list[ThreadEntry]:
        """`entries`, a page of the Thread's path, with the translations they lack. The path is
        read only for a request that lacks some its step may have."""
        lacking = [entry.number for entry in entries if self._may_lack(entry)]
        if not lacking:
            return list(entries)
        path = await self._context.log.read_path(thread, limit=lacking[-1])
        return [
            await self._filled(entry, path[: entry.number]) if entry.number in lacking else entry
            for entry in entries
        ]

    async def _filled(self, entry: ThreadEntry, path: Sequence[ThreadEntry]) -> ThreadEntry:
        payload = entry.payload
        if not isinstance(payload, HumanStepRequestedPayload):
            return entry
        try:
            translations = await self._translations(payload, path)
        except DmwError:
            return entry
        if translations is None:
            return entry
        filled = payload.model_copy(update={"translations": translations})
        return entry.model_copy(update={"payload": filled})

    async def _translations(
        self, request: HumanStepRequestedPayload, path: Sequence[ThreadEntry]
    ) -> dict[str, RequestTranslation] | None:
        outline = await self._context.outlines.path_outline(path)
        step = None if outline is None else outline.step(request.step_key)
        if step is None or str(step.step) != request.step:
            return None
        if request.step not in self._read:
            opened = await self._context.content.process_items.open_step(step.step)
            definition = opened.definition
            self._read[request.step] = (
                request_translations(definition)
                if isinstance(definition, HumanStepDefinition)
                else None
            )
        return self._read[request.step]

    def _may_lack(self, entry: ThreadEntry) -> bool:
        """Whether the entry requests a person step without translations, unless its step was
        read and has none."""
        payload = entry.payload
        return (
            isinstance(payload, HumanStepRequestedPayload)
            and payload.translations is None
            and self._read.get(payload.step, {}) is not None
        )
