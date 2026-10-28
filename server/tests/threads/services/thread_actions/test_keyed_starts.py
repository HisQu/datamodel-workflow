"""Spec: a key names one start (threads.md T-3; BA15D-01). A start cut off between its record
and its first entry keeps what it meant: a later start under the key that means something else
is refused, even where Python finds the two equal (JSON's `true` and `1`), and the start owner
completes it as it was meant. Module B's resolution of start values stands aside here, giving
them as they came. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.services.process.process_contracts import ProcessContractService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import ThreadStartedPayload
from tests.threads.services.thread_actions.test_presentation_start_recovery import (
    cut_off_after_the_record,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import GivenType
    from dmw.kernel.refs import CollectionVersionRef, VersionRef
    from dmw.threads.services.turns.runner_parts import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _values_as_given(monkeypatch: pytest.MonkeyPatch) -> None:
    async def as_given(
        self: ProcessContractService,
        version: CollectionVersionRef,
        workflow: VersionRef,
        available: tuple[GivenType, ...],
        values: Mapping[str, JsonValue],
    ) -> Mapping[str, JsonValue]:
        del self, version, workflow, available
        return dict(values)

    monkeypatch.setattr(ProcessContractService, "start_values", as_given)


async def _start(world: World, flag: JsonValue) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional keyed start",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="keyed",
        input_values={"annotate.flag": flag},
    )


async def test_another_value_under_a_cut_off_starts_key_is_refused(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol F1 on 9eb85b0e: `true` and `1` are different requests."""
    _values_as_given(monkeypatch)
    cut_off_after_the_record(monkeypatch, None)
    with pytest.raises(DmwError):
        await _start(world, True)  # noqa: FBT003 - the value under test

    with pytest.raises(DmwError) as refused:
        await _start(world, 1)

    assert refused.value.code is ErrorCode.IDEMPOTENCY_KEY_CONFLICT
    resumed = await world.threads.starts.resume(world.host, "keyed")
    assert resumed is not None
    started = resumed.path[0].payload
    assert isinstance(started, ThreadStartedPayload)
    assert started.input_values == {"annotate.flag": True}
    assert started.input_values["annotate.flag"] is True, "as it was meant"
    again = await _start(world, True)  # noqa: FBT003 - the value under test
    assert again.thread.thread_id == resumed.thread.thread_id, "the same request, its Thread"
