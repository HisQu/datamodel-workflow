"""Spec: F148 (Johannes, 2 Nov, 18:19: "see what things were exactly filledi n with inputs that
i coudl expand … Same as reviwing them beofre the step goes"). Before an agent step runs, the
Run reads each part its prompt fills itself, with the text its turn will send, and the prompt
as filled; the read writes nothing, and when the step then runs its prompt is exactly that
text. A part whose input has no value yet says so, and the others are still filled. Through
the real path over a disposable MongoDB with a fake connector; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import (
    InputTarget,
    PromptContent,
    StepContent,
    WorkflowInputDeclaration,
    input_target,
    step_declarations,
)
from dmw.kernel.errors import ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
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

NOTE: Final = "Valdoria's register lists each fictional harbour once."


async def test_before_a_step_runs_its_parts_show_the_text_its_turn_then_sends(
    world: World,
) -> None:
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = (await proposal.add(LABELS)).split("@")[0]
    step = await proposal.add(annotation_step(prompt, labels, required=False))
    loaded = await _start(world, proposal, step)
    thread_id = loaded.thread.thread_id

    parts = await world.threads.reads.prompt_parts(thread_id, "annotate", reader=world.host)

    by_name = {part.use.placeholder: part for part in parts.parts}
    assert set(by_name) == {"document", "labels"}
    label_part = by_name["labels"]
    assert (label_part.use.source, label_part.use.selector_kind) == ("selector", "label_list")
    assert label_part.text is not None
    assert "- person (Person): An invented person." in label_part.text
    assert "Guidelines: Mark names only." in label_part.text
    entry_part = by_name["document"]
    assert entry_part.use.references_read == (world.bindings.subject,)
    assert entry_part.text is not None
    assert entry_part.text != ""
    assert parts.prompt is not None
    assert label_part.text in parts.prompt
    assert entry_part.text in parts.prompt
    after_read = (await world.threads.runner.load(thread_id)).path
    assert len(after_read) == len(loaded.path), "reading the parts writes nothing"

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        sent = [
            str(at(block, "text"))
            for block in _input_blocks(started_turns(socket)[0])
            if at(block, "purpose") == InputPurpose.STEP_PROMPT.value
        ]
    assert sent == [parts.prompt]


async def test_a_part_waiting_for_its_input_says_so_and_the_others_are_filled(
    world: World,
) -> None:
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Comment", text="Entry:\n{document}\n\nNote: {note}")
    )
    comment = _comment_step(prompt)
    step = await proposal.add(comment)
    loaded = await _start(world, proposal, step, start="on_request", asked=comment)
    thread_id = loaded.thread.thread_id

    waiting = await world.threads.reads.prompt_parts(thread_id, "annotate", reader=world.host)
    by_name = {part.use.placeholder: part for part in waiting.parts}
    assert (by_name["note"].text, by_name["note"].problem) == (None, None)
    assert by_name["note"].input == "note"
    assert by_name["document"].text is not None
    assert waiting.prompt is None

    given = await world.threads.reads.prompt_parts(
        thread_id, "annotate", reader=world.host, values={"note": NOTE}
    )
    by_name = {part.use.placeholder: part for part in given.parts}
    assert by_name["note"].text == NOTE
    assert given.prompt is not None
    assert given.prompt.endswith(f"Note: {NOTE}")


async def test_one_input_without_its_value_leaves_only_its_own_part_unfilled(
    world: World,
) -> None:
    """Sol r1 S2: a given input's part is filled while another required one still waits."""
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Sign", text="{document} {note} {signature}")
    )
    signed = _comment_step(prompt, signed=True)
    step = await proposal.add(signed)
    loaded = await _start(world, proposal, step, start="on_request", asked=signed)

    parts = await world.threads.reads.prompt_parts(
        loaded.thread.thread_id, "annotate", reader=world.host, values={"note": NOTE}
    )
    by_name = {part.use.placeholder: part for part in parts.parts}
    assert by_name["note"].text == NOTE
    assert (by_name["signature"].text, by_name["signature"].problem) == (None, None)
    assert parts.prompt is None


async def test_a_picked_item_the_run_cannot_read_marks_its_part_and_the_rest_fill(
    world: World,
) -> None:
    """Sol r2 N1: a picked item outside the Run's content version is the problem its part
    shows; the entry is still filled, and the prompt isn't."""
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Comment", text="{document} {note}")
    )
    picking = _comment_step(prompt, note_accepts="item")
    step = await proposal.add(picking)
    loaded = await _start(world, proposal, step, start="on_request", asked=picking)

    elsewhere = f"{ItemId.generate()}@{'c' * 40}"
    parts = await world.threads.reads.prompt_parts(
        loaded.thread.thread_id, "annotate", reader=world.host, values={"note": elsewhere}
    )
    by_name = {part.use.placeholder: part for part in parts.parts}
    problem = by_name["note"].problem
    assert problem is not None
    assert problem.code == ErrorCode.RESOURCE_NOT_FOUND.identifier
    assert by_name["document"].text is not None
    assert parts.prompt is None


async def _start(
    world: World,
    proposal: Proposal,
    step: str,
    *,
    start: str = "automatic",
    asked: StepContent | None = None,
) -> LoadedThread:
    """The Run; `asked`, the step's content, whose required inputs nothing binds: the Workflow
    declares them as given by a person (W-7 option B)."""
    content = workflow([use("annotate", step, start=start)])
    if asked is not None:
        declared = tuple(
            WorkflowInputDeclaration(
                **declaration.model_dump(), destination=f"annotate.{declaration.name}"
            )
            for declaration in step_declarations(asked.definition, None).inputs
            if declaration.required
            and input_target(asked.definition, declaration) is InputTarget.SLOT
        )
        content = content.model_copy(update={"declared_inputs": declared})
    pipeline = await proposal.add(content)
    version = await proposal.merge()
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Read a fictional entry's prompt parts",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


def _comment_step(prompt: str, *, signed: bool = False, note_accepts: str = "text") -> StepContent:
    """A step whose prompt reads the entry and a required note; `signed`: a required signature
    too."""
    inputs = {"note": {"accepts": [note_accepts], "required": True}}
    placeholders = {"note": {"source": "input", "input": "note"}}
    if signed:
        inputs["signature"] = {"accepts": ["text"], "required": True}
        placeholders["signature"] = {"source": "input", "input": "signature"}
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "agent",
                "name": "Comment on the entry",
                "description": "Comments on an invented entry with a participant's note.",
                "prompt": prompt,
                "placeholders": {
                    "document": {
                        "source": "selector",
                        "selector": {
                            "kind": "subject_text",
                            "version": 1,
                            "scope": "document",
                            "render": "plain",
                        },
                    },
                    **placeholders,
                },
                "inputs": inputs,
                "skills": [],
                "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
                "output": {"kind": "text"},
                "session": {"mode": "isolated"},
                "context_compaction": {"method": "none", "version": 1, "parameters": {}},
                "requirements": [{"capability": "text", "equals": True}],
                "limits": None,
            },
        }
    )


def _input_blocks(start: dict[str, object]) -> list[object]:
    blocks = start["input"]
    assert isinstance(blocks, list)
    return blocks
