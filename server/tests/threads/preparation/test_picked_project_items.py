"""Spec: Q1 option A (Johannes, 3 Nov, 09:06, via the orchestrator; IM-THREAD, "changeable per Run
like any input"): a Run gives another version of a part its step reads from the project, such as
another label list, as a run value. The part reads that version, before the step runs and in the
turn it sends, and the turn records what it read; the step's definition and the Workflow stay as
they are. Without a value the step reads its own item. Through the real path over a disposable
MongoDB with a fake connector; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import LabelListContent
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.protocol.turns import InputPurpose
from tests.support import at
from tests.threads.batch_support import started_turns
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

SHIPS: Final = LabelListContent.model_validate(
    {
        "kind": "label_list",
        "name": "Fictional harbour labels",
        "description": "Ships of the invented register.",
        "labels": [
            {
                "key": "ship",
                "name": "Ship",
                "description": "An invented ship.",
                "guidelines": "",
                "examples": [],
                "ontology_terms": [],
            }
        ],
    }
)


async def test_a_run_reads_the_label_list_it_picked_before_and_when_its_step_runs(
    world: World,
) -> None:
    loaded, ships = await _start(world)
    thread_id = loaded.thread.thread_id

    own = await world.threads.reads.prompt_parts(thread_id, "annotate", reader=world.host)
    own_labels = {part.use.placeholder: part for part in own.parts}["labels"]
    assert own_labels.input == "labels"
    assert own_labels.text is not None
    assert "- person (Person)" in own_labels.text

    picked = await world.threads.reads.prompt_parts(
        thread_id, "annotate", reader=world.host, values={"labels": ships}
    )
    picked_labels = {part.use.placeholder: part for part in picked.parts}["labels"]
    assert picked_labels.text is not None
    assert "- ship (Ship): An invented ship." in picked_labels.text
    assert "person" not in picked_labels.text
    assert picked_labels.use.references_read == (ships,)

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="annotate",
            step=None,
            input_entries={},
            input_values={"labels": ships},
            client_key="run-with-ships",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        sent = [
            str(at(block, "text"))
            for block in _blocks(started_turns(socket)[0])
            if at(block, "purpose") == InputPurpose.STEP_PROMPT.value
        ]
    assert sent == [picked.prompt]
    (requested,) = [
        entry.payload
        for entry in (await world.threads.runner.load(thread_id)).path
        if isinstance(entry.payload, TurnRequestedPayload)
    ]
    (labels_use,) = [
        use for use in requested.versions_used.placeholders if use.placeholder == "labels"
    ]
    assert labels_use.references_read == (ships,)
    assert requested.versions_used.workflow == loaded.view.workflow, "the Workflow stays"


async def _start(world: World) -> tuple[LoadedThread, str]:
    """The Run, whose step reads the fictional register labels by item, and the version of
    another label list in its content version."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = (await proposal.add(LABELS)).split("@")[0]
    ships = await proposal.add(SHIPS)
    step = await proposal.add(annotation_step(prompt, labels, required=False))
    pipeline = await proposal.add(workflow([use("annotate", step, start="on_request")]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate a fictional entry with another label list",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded, ships


def _blocks(start: dict[str, object]) -> list[object]:
    blocks = start["input"]
    assert isinstance(blocks, list)
    return blocks
