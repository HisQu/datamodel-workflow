"""Spec: reviews.md R-8: an input of a picked step that no picked step fills is left open, and a
required one its step gives no default for becomes an input of the Workflow (W-7), which stores its
inputs only then. A required slot that needs an entry is refused. No value the Run was given is
kept. The Thread logs are synthetic, the content module is real. Fictional texts."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent, StepContent, StepStart
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, TurnId
from dmw.threads import WorkflowPick
from dmw.threads.domain.entries import HumanStepInput
from tests.content.fictional_definitions import new_reference
from tests.content.process.item_checks.test_few_shot_examples import _examples_selector
from tests.content.process.test_project_libraries import merged
from tests.content.process.test_workflow_saving import AUTHOR, _saving
from tests.support import at, each
from tests.threads.log_builder import LogBuilder
from tests.threads.process_support import change_set_review_step, subject_input

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads import SavedWorkflow

pytestmark = pytest.mark.asyncio

GIVEN: Final = "Only the harbours north of Sonstwo"
STRING: Final = "http://www.w3.org/2001/XMLSchema#string"
TEXT: Final[JsonValue] = {"accepts": ["text"], "required": True}
OPTIONAL: Final[JsonValue] = {"accepts": ["text"], "required": False}
REFS: Final[JsonValue] = {"accepts": ["item_refs"], "required": True}


def _declared(name: str, *, required: bool = True, default: str | None = None) -> JsonValue:
    accepts: JsonValue = [{"type": STRING}]
    words: dict[str, JsonValue] = {"label": name.capitalize(), "description": ""}
    return {"name": name, "accepts": accepts, "required": required, "default": default, **words}


def _person(
    name: str,
    slots: dict[str, JsonValue],
    *declared: JsonValue,
    response: JsonValue = None,
) -> StepContent:
    definition: dict[str, JsonValue] = {
        "kind": "human",
        "name": name,
        "description": "",
        "instructions": "Read the fictional notes.",
        "inputs": slots,
        "response": response or {"kind": "text"},
    }
    if declared:
        definition["declared_inputs"] = list(declared)
    return StepContent.model_validate({"kind": "step", "definition": definition})


def _agent(prompt: str, sources: JsonValue, slots: JsonValue) -> StepContent:
    definition: JsonValue = {
        "kind": "agent",
        "name": "Mark the entry",
        "description": "",
        "prompt": prompt,
        "placeholders": sources,
        "inputs": slots,
        "skills": [],
        "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
        "output": {"kind": "text"},
        "session": {"mode": "isolated"},
        "context_compaction": {"method": "none", "version": 1, "parameters": {}},
        "requirements": [{"capability": "text", "equals": True}],
        "limits": None,
    }
    return StepContent.model_validate({"kind": "step", "definition": definition})


WRITE: Final = _person("Write notes", {})
RELEASE: Final = _person(
    "Describe the release",
    {"release": {"accepts": ["release_request"], "required": True}},
    response={"kind": "release_part", "part": "metadata", "input": "release"},
)
COMPARE: Final = _person(
    "Compare notes",
    {"note": TEXT, "tone": TEXT, "aside": OPTIONAL},
    _declared("note"),
    _declared("tone", default="plain"),
    _declared("aside", required=False),
)


async def _added(
    content: ContentModule, project: ProjectId, *items: StepContent | PromptContent
) -> list[str]:
    view = await merged(content, project, [CreateItem(item) for item in items])
    return [new_reference(view, item.item_kind, item.name) for item in items]


async def _marking(
    content: ContentModule, project: ProjectId, guided: JsonValue = TEXT, reads: str = "guide"
) -> str:
    """An agent step that reads the document the Run works on and a guide, by default required,
    whose placeholder is `reads`."""
    text = PromptContent(kind="prompt", name="Mark", text=f"Mark {{units}} by {{{reads}}}.")
    (prompt,) = await _added(content, project, text)
    guide: JsonValue = {"source": "input", "input": "guide"}
    units = subject_input()
    assert isinstance(units, dict)
    (step,) = await _added(
        content, project, _agent(prompt, {**units, reads: guide}, {"guide": guided})
    )
    return step


def _answered(log: LogBuilder, step: str, **read: int | None) -> tuple[int, int]:
    """A person step, each input read from an entry or, for `None`, given by hand: its request
    and its answer."""
    request = log.human_step("read")
    inputs = tuple(
        HumanStepInput(slot=slot, from_entry=entry, part=None, text=GIVEN, value=None)
        for slot, entry in read.items()
    )
    payload = log.entries[-1].payload.model_copy(update={"step": step, "inputs": inputs})
    log.entries[-1] = log.entries[-1].model_copy(update={"payload": payload})
    return request, log.answered(request)


def _ran(log: LogBuilder, step: str | None, slot: str = "guide", *covers: int) -> int:
    """An agent's finished turn: the step with `slot` given by hand, or a reply."""
    turn = TurnId.generate()
    key = None if step is None else "mark"
    values: dict[str, JsonValue] = {} if step is None else {slot: GIVEN}
    request = log.requested(turn, step_key=key, step=step, covers=covers, input_values=values)
    log.finished(turn, request)
    return request


async def _save(
    content: ContentModule, project: ProjectId, log: LogBuilder, *entries: int
) -> SavedWorkflow:
    return await _saving(log, project, content).save_as_workflow(
        log.thread_id,
        saved_at=log.entries[-1].number,
        picks=[WorkflowPick(entry, None, StepStart.ON_REQUEST) for entry in entries],
        name="Fictional reading",
        description="",
        actor=AUTHOR,
    )


async def _stored(content: ContentModule, saved: SavedWorkflow) -> JsonValue:
    """The saved Workflow's file as it lies in the change set, before any reading derives."""
    (item,) = (i for i in saved.change_set.diff.items if i.kind is ProjectItemKind.WORKFLOW)
    assert item.new is not None
    stored: JsonValue = json.loads(await content.project_content.item_file(item.new))
    return stored


async def _asked(
    content: ContentModule, project: ProjectId, log: LogBuilder
) -> dict[int, list[tuple[str, int | None]]]:
    """Per listed entry, the inputs it is said to ask for and the entry that would fill each."""
    offer = await _saving(log, project, content).save_offer(log.thread_id)
    return {
        item.entry_number: [(i.planned.declaration.label, i.filled_by) for i in item.open_inputs]
        for item in offer.candidates
    }


@pytest.mark.parametrize("maker", ["picked", "left out", "a message"])
async def test_an_input_no_picked_step_fills_is_asked_for_and_no_value_is_kept(
    content_module: ContentModule, maker: str
) -> None:
    """Beside a reply, whose step the same change creates. The document is still asked for, a
    slot with a default and an optional one are not, and a picked maker is wired."""
    project = ProjectId.generate()
    write, compare = await _added(content_module, project, WRITE, COMPARE)
    mark = await _marking(content_module, project)
    log = LogBuilder().started(workflow=False)
    said = log.message("Name the fictional harbours.")
    reply = _ran(log, None, "", said)
    written, notes = _answered(log, write)
    marked = _ran(log, mark)
    note = said if maker == "a message" else notes
    compared, _ = _answered(log, compare, note=note, tone=None, aside=None)
    makers = [written] if maker == "picked" else []

    saved = await _save(content_module, project, log, reply, *makers, marked, compared)

    stored = await _stored(content_module, saved)
    note_asked = [] if makers else [("note", "read.note")]
    asked = [("subject", "mark.subject"), ("guide", "mark.guide"), *note_asked]
    declared = each(stored, "declared_inputs")
    assert [(at(item, "name"), at(item, "destination")) for item in declared] == asked
    assert all(at(item, "required") and at(item, "default") is None for item in declared)
    for item in saved.change_set.diff.items:
        assert item.new is not None
        assert GIVEN.encode() not in await content_module.project_content.item_file(item.new)
    assert await _asked(content_module, project, log) == {
        reply: [],
        written: [],
        marked: [("Guide", None)],
        compared: [("Note", None if maker == "a message" else written)],
    }


async def test_a_save_that_leaves_no_required_slot_open_stores_no_inputs(
    content_module: ContentModule,
) -> None:
    """Every save that worked before keeps its file: its inputs stay derived, the one its step
    declares required on an optional slot included, which the dialog names all the same."""
    project = ProjectId.generate()
    focus = _person("Read a focus", {"focus": OPTIONAL}, _declared("focus"))
    write, compare, focused = await _added(content_module, project, WRITE, COMPARE, focus)
    log = LogBuilder().started(workflow=False)
    written, notes = _answered(log, write)
    compared, _ = _answered(log, compare, note=notes, tone=None, aside=None)
    read, _ = _answered(log, focused, focus=None)

    saved = await _save(content_module, project, log, written, compared, read)

    stored = await _stored(content_module, saved)
    assert isinstance(stored, dict)
    assert "declared_inputs" not in stored
    assert (await _asked(content_module, project, log))[read] == [("Focus", None)]


@pytest.mark.parametrize("needs_entry", ["a review's subject", "a release", "a ranking"])
async def test_a_required_slot_that_needs_an_entry_is_refused_and_nothing_is_written(
    content_module: ContentModule, needs_entry: str
) -> None:
    """The ranking's slot also where a plain placeholder reads it, which a value would fill. It
    is no question, so the open input beside it doesn't hide it."""
    project = ProjectId.generate()
    (compare,) = await _added(content_module, project, COMPARE)
    log = LogBuilder().started(workflow=False)
    said = log.message("Fictional.")
    if needs_entry == "a ranking":
        text = PromptContent(kind="prompt", name="Rank", text="{examples} {names}")
        (prompt,) = await _added(content_module, project, text)
        sources: JsonValue = {
            "examples": _examples_selector({"source": "ranking", "input": "similar"}),
            "names": {"source": "input", "input": "similar"},
        }
        (step,) = await _added(content_module, project, _agent(prompt, sources, {"similar": REFS}))
        slot, entry = "similar", _ran(log, step, "similar")
    else:
        slot = "release" if needs_entry == "a release" else "change_set"
        asking = RELEASE if needs_entry == "a release" else change_set_review_step()
        (step,) = await _added(content_module, project, asking)
        entry, _ = _answered(log, step, **{slot: said})
    compared, _ = _answered(log, compare, note=None)
    changes = content_module.project_change_sets
    before = await changes.list_change_sets(project, state=None, limit=50)

    assert (await _asked(content_module, project, log))[entry] == []
    with pytest.raises(DmwError) as refused:
        await _save(content_module, project, log, entry, compared)

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    (problem,) = each(refused.value.details["problems"])
    assert at(problem, "message") == f"Required input '{slot}' is not bound."
    assert await changes.list_change_sets(project, state=None, limit=50) == before


async def test_a_save_asks_for_sixty_inputs_at_most_the_document_included(
    content_module: ContentModule,
) -> None:
    project = ProjectId.generate()
    wide, rest, one = await _added(
        content_module,
        project,
        _person("Read twenty", {f"part_{number}": TEXT for number in range(20)}),
        _person("Read eighteen", {f"part_{number}": TEXT for number in range(18)}),
        COMPARE,
    )
    mark = await _marking(content_module, project)
    log = LogBuilder().started(workflow=False)
    sixty = [_ran(log, mark), *(_answered(log, step)[0] for step in (wide, wide, rest))]
    last, _ = _answered(log, one, note=None)
    changes = content_module.project_change_sets
    before = await changes.list_change_sets(project, state=None, limit=50)

    with pytest.raises(DmwError) as refused:
        await _save(content_module, project, log, *sixty, last)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details == {"field": "steps", "rule": "too_many_inputs"}
    assert await changes.list_change_sets(project, state=None, limit=50) == before
    stored = await _stored(content_module, await _save(content_module, project, log, *sixty))
    assert len(each(stored, "declared_inputs")) == 60


async def test_a_step_that_does_not_open_is_left_out_and_the_rest_is_listed(
    content_module: ContentModule,
) -> None:
    """As a log brought in from elsewhere may name one: another project's, one that never was,
    and the project's own item at a version it never had. The save answers each the same."""
    project = ProjectId.generate()
    write, compare = await _added(content_module, project, WRITE, COMPARE)
    (foreign,) = await _added(content_module, ProjectId.generate(), WRITE)
    own_and_unknown = (write.partition("@")[0], ItemId.generate())
    never = [f"{item}@{'1' * length}" for item in own_and_unknown for length in (40, 64)]
    log = LogBuilder().started(workflow=False)
    unopened = [_answered(log, step)[0] for step in (foreign, *never)]
    written, notes = _answered(log, write)
    compared, _ = _answered(log, compare, note=notes)

    listed = await _asked(content_module, project, log)

    assert listed == {written: [], compared: [("Note", written)]}
    for entry in unopened:
        with pytest.raises(DmwError) as refused:
            await _save(content_module, project, log, entry)
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
