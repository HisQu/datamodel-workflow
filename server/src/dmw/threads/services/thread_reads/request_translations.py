"""Person-step requests recorded before they recorded their own translations (W-22, T-1b),
served with them: from the exact pinned definition each request names, read once per pinned
version. A pinned version never changes, so what was read holds for the process's life."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import HumanStepDefinition
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.preparation.turn_inputs import request_translations

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.threads.domain.entries import RequestTranslation, ThreadEntry


@final
class RequestTranslationFill:
    __slots__ = ("_content", "_read")

    def __init__(self, content: ContentModule) -> None:
        self._content = content
        self._read: dict[str, dict[str, RequestTranslation] | None] = {}

    async def filled(self, entries: Sequence[ThreadEntry]) -> list[ThreadEntry]:
        return [await self._filled(entry) for entry in entries]

    async def _filled(self, entry: ThreadEntry) -> ThreadEntry:
        payload = entry.payload
        if not isinstance(payload, HumanStepRequestedPayload) or payload.translations is not None:
            return entry
        if payload.step not in self._read:
            opened = await self._content.process_items.open_step(VersionRef.parse(payload.step))
            definition = opened.definition
            self._read[payload.step] = (
                request_translations(definition)
                if isinstance(definition, HumanStepDefinition)
                else None
            )
        translations = self._read[payload.step]
        if translations is None:
            return entry
        filled = payload.model_copy(update={"translations": translations})
        return entry.model_copy(update={"payload": filled})
