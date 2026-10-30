"""Spec: W-22 T-1b (the product lead, 30 Oct): a person-step request recorded without its
translations is served with them, from the exact pinned definition it names, read once per
pinned version; a request with its own keeps them. Pure, with a fictional content reader."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.threads.domain.entries import HumanStepRequestedPayload, RequestTranslation
from dmw.threads.services.thread_reads.request_translations import RequestTranslationFill
from tests.threads.log_builder import LogBuilder
from tests.threads.preparation.test_human_step_request import _STEP

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import VersionRef

pytestmark = pytest.mark.asyncio

GERMAN = RequestTranslation(
    instructions="Entscheiden Sie, ob die Markierungen stimmen.", choice_labels={"hold": "Stimmen"}
)
FRENCH = RequestTranslation(instructions="Décidez.")


async def test_older_requests_are_served_with_the_pinned_definitions_translations() -> None:
    opened: list[VersionRef] = []

    async def open_step(reference: VersionRef) -> object:
        opened.append(reference)
        return _STEP

    reader = SimpleNamespace(process_items=SimpleNamespace(open_step=open_step))
    log = LogBuilder().started(workflow=True)
    *_, own = (log.human_step("review") for _ in range(3))
    entries = list(log.entries)
    recorded = entries[own - 1].payload
    assert isinstance(recorded, HumanStepRequestedPayload)
    with_own = recorded.model_copy(update={"translations": {"fr": FRENCH}})
    entries[own - 1] = entries[own - 1].model_copy(update={"payload": with_own})

    served = await RequestTranslationFill(cast("ContentModule", reader)).filled(entries)

    shown = [
        entry.payload.translations
        for entry in served
        if isinstance(entry.payload, HumanStepRequestedPayload)
    ]
    assert shown == [{"de": GERMAN}, {"de": GERMAN}, {"fr": FRENCH}]
    assert len(opened) == 1, "one read per pinned version"
    assert [entry.number for entry in served] == [entry.number for entry in entries]
