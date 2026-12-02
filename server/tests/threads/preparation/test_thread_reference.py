"""An agent can read any Thread entry it sees by number (SA-07): the turn note names its
Thread and, on a fork, the Thread its first entries come from; `#N` reads entry N of the
session's own path."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import StepContent
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.preparation.preamble import thread_reference_line
from tests.threads.fictional_threads import (
    ANNOTATION_PROMPT,
    LABELS,
    annotation_step,
    one_step_workflow,
)
from tests.threads.hub_support import connected
from tests.threads.log_builder import LogBuilder
from tests.threads.process_support import Proposal

if TYPE_CHECKING:
    from tests.threads.support import World


@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize("segment", ["", "#subentry.1"])
async def test_the_turn_note_names_the_subject_whatever_the_step_names(
    world: World,
    segment: str,
) -> None:
    """Spec: PK-9 / BW-C-03: source reads never require a guessed document reference; and
    threads.md T-3a: every turn may read the sources, whether its step names the read or not."""
    for source_tool in (True, False):
        proposal = Proposal(world)
        prompt, labels = await proposal.add(ANNOTATION_PROMPT), await proposal.add(LABELS)
        original = annotation_step(prompt, labels.split("@")[0], required=False)
        definition = original.model_dump(mode="json")
        definition["definition"]["tools"]["dmw"] = (
            ["read_source_text", "submit_annotations"] if source_tool else ["submit_annotations"]
        )
        step = await proposal.add(StepContent.model_validate(definition))
        workflow = await proposal.add(one_step_workflow(step, start="automatic"))
        version = await proposal.merge()
        subject = f"{world.document}{segment}"
        loaded = await world.threads.starts.start(
            project_id=world.project_id,
            title="Read the fictional subject",
            workflow=VersionRef.parse(workflow),
            bindings=world.bindings.model_copy(
                update={"subject": subject, "content_version": str(version)}
            ),
            settings=world.settings(),
            actor=world.host,
            client_key=f"source-reference-{source_tool}",
        )
        async with connected(world) as socket:
            await world.threads.hosting.attach(
                loaded.thread.thread_id, world.connector_id, world.host
            )
            await socket.wait_for("turn.start")
            loaded = await world.threads.runner.load(loaded.thread.thread_id)
            request = next(
                e.payload for e in loaded.path if isinstance(e.payload, TurnRequestedPayload)
            )
            note = next(block.text for block in request.input if block.purpose == "turn_note")
            assert subject in note


def test_the_line_names_the_thread_and_how_to_read_an_entry() -> None:
    log = LogBuilder().started(workflow=False)
    log.message("A fictional question about Sonstwo.")
    line = thread_reference_line(str(log.thread_id), log.entries)
    assert f"This is DMW Thread {log.thread_id}" in line
    assert "`#N`" in line
    assert "continues" not in line


def test_on_a_fork_the_line_names_where_its_first_entries_come_from() -> None:
    parent = LogBuilder().started(workflow=False)
    parent.message("A fictional question.")
    parent.message("A fictional answer.")
    last = parent.entries[-1].number
    fork = LogBuilder(first=last + 1).forked(f"{parent.thread_id}#{last}")
    fork.message("A fictional follow-up.")
    line = thread_reference_line(str(fork.thread_id), [*parent.entries, *fork.entries])
    assert f"This is DMW Thread {fork.thread_id}" in line
    assert f"#1 to #{last} are Thread {parent.thread_id}'s" in line


def test_a_bare_entry_number_names_the_entry_on_the_given_thread() -> None:
    thread = ThreadId.generate()
    other = ThreadId.generate()
    assert ThreadEntryRef.parse_on("#12", thread) == ThreadEntryRef(thread, 12)
    assert ThreadEntryRef.parse_on(f"{other}#3", thread) == ThreadEntryRef(other, 3)
    for invalid in ("#0", "#", "12", "#x"):
        with pytest.raises(DmwError):
            ThreadEntryRef.parse_on(invalid, thread)
