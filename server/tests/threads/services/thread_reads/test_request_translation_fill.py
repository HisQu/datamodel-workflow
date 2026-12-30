"""Spec: W-22 T-1b (the product lead, 30 Oct): a person-step request recorded without its
translations is served with them, from the exact pinned definition it names, read once per
pinned version; a request with its own keeps them, and one naming another step than its Run's
Workflow has is served as recorded. A step known to have none costs no read of the path. Pure,
with a fictional content reader."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.threads.domain.entries import HumanStepRequestedPayload, RequestTranslation
from dmw.threads.services.thread_reads.request_translations import RequestTranslationFill
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.preparation.test_human_step_request import _STEP

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext

pytestmark = pytest.mark.asyncio

GERMAN = RequestTranslation(
    instructions="Entscheiden Sie, ob die Markierungen stimmen.", choice_labels={"hold": "Stimmen"}
)
FRENCH = RequestTranslation(instructions="Décidez.")


async def test_older_requests_are_served_with_the_pinned_definitions_translations() -> None:
    opened: list[VersionRef] = []
    read: list[int] = []
    step = _STEP

    async def open_step(reference: VersionRef) -> object:
        opened.append(reference)
        return step

    log = LogBuilder().started(workflow=True)
    *_, other, own = (log.human_step("review") for _ in range(4))
    entries = list(log.entries)
    named = entries[other - 1].payload.model_copy(update={"step": str(OUTLINE.steps[0].step)})
    entries[other - 1] = entries[other - 1].model_copy(update={"payload": named})
    recorded = entries[own - 1].payload
    assert isinstance(recorded, HumanStepRequestedPayload)
    with_own = recorded.model_copy(update={"translations": {"fr": FRENCH}})
    entries[own - 1] = entries[own - 1].model_copy(update={"payload": with_own})

    async def path_outline(_path: object) -> object:
        return OUTLINE

    async def read_path(_thread: object, *, limit: int) -> object:
        read.append(limit)
        return entries[:limit]

    context = SimpleNamespace(
        content=SimpleNamespace(process_items=SimpleNamespace(open_step=open_step)),
        outlines=SimpleNamespace(path_outline=path_outline),
        log=SimpleNamespace(read_path=read_path),
    )
    fill = RequestTranslationFill(cast("ServiceContext", context))

    served = await fill.filled(cast("ThreadRecord", None), entries)

    shown = [
        entry.payload.translations
        for entry in served
        if isinstance(entry.payload, HumanStepRequestedPayload)
    ]
    assert shown == [{"de": GERMAN}, {"de": GERMAN}, None, {"fr": FRENCH}]
    assert len(opened) == 1, "one read per pinned version"
    assert [entry.number for entry in served] == [entry.number for entry in entries]

    plain = _STEP.definition.model_copy(update={"translations": None})
    step, read[:] = _STEP.model_copy(update={"definition": plain}), []
    fill, page = RequestTranslationFill(cast("ServiceContext", context)), entries[: other - 1]
    for _ in range(2):
        assert await fill.filled(cast("ThreadRecord", None), page) == page
    assert len(read) == 1
