"""Spec: reviews.md R-8 and PRV-198: a short plain value a picked step was given is kept as the
new Workflow's default where the pick names its input, read from that entry's own request; with no
name the file is as it was before. The list offers exactly what a save keeps. The Thread logs hold
values as a live turn writes them, the content module is real. Fictional texts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.routes.content.change_sets.workflow_saves import GivenValueBody
from dmw.content.process.tools import parse_tool
from dmw.content.public.process import StepStart, ToolStepDefinition, ValueKind
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, TurnId
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import WorkflowPick
from dmw.threads.domain.entries import HumanStepInput
from dmw.threads.domain.tool_turn_entries import ToolInputUse
from dmw.threads.domain.turn_entries import (
    ToolValueOutput,
)
from dmw.threads.preparation.tool_values import tool_value
from dmw.threads.protocol.tool_turns import tool_value_digest
from dmw.threads.protocol.turns import TurnOutcome
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_project_libraries import merged
from tests.content.process.test_saved_open_inputs import (
    OPTIONAL,
    TEXT,
    WRITE,
    _added,
    _answered,
    _declared,
    _marking,
    _person,
    _ran,
    _stored,
)
from tests.content.process.test_workflow_saving import AUTHOR, _saving
from tests.support import at, each
from tests.threads.log_builder import BINDINGS, LogBuilder
from tests.threads.process_support import tool_step
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads import SavedWorkflow
    from dmw.threads.domain.saved_picks import SaveCandidate

pytestmark = pytest.mark.asyncio

GIVEN: Final = "Only the harbours north of Sonstwo"
SCALES: Final = (
    TOOL_FILE.replace("expand_abbreviations", "weigh_a_remark")
    .replace('[inputs.units]\n// accepts = ["text_units"]', '[inputs.said]\n// accepts = ["text"]')
    .replace(
        '// [parameters.case_sensitive]\n// type = "boolean"\n// default = false',
        '// [parameters.strict]\n// type = "boolean"\n// default = true\n//\n'
        '// [parameters.limit]\n// type = "integer"\n// default = 5\n//\n'
        '// [parameters.scale]\n// type = "enum"\n// values = ["fine", "very_coarse"]\n'
        '// default = "fine"\n//\n'
        '// [parameters.unit]\n// type = "string"\n// default = "stone"',
    )
    .replace('[outputs.expanded]\n// kind = "text_units"', '[outputs.note]\n// kind = "text"')
)
OWN: Final[dict[str, JsonValue]] = {"strict": True, "limit": 5, "scale": "fine", "unit": "stone"}
READ: Final = _person(
    "Read the notes",
    {"focus": TEXT, "tone": TEXT, "aside": OPTIONAL},
    _declared("focus"),
    _declared("tone", default="plain"),
    _declared("aside", required=False),
)


async def _scales(
    content: ContentModule, project: ProjectId, slot: str = "remark", *, required: bool = True
) -> str:
    """A tool step with a text slot and a yes or no, a number, a choice and a text to set."""
    needs = f"required = {str(required).lower()}"
    tool = parse_tool(SCALES.replace("required = true", needs).encode()).content
    view = await merged(content, project, [CreateItem(tool)])
    step = tool_step(
        new_reference(view, ProjectItemKind.TOOL, tool.name),
        name="Weigh the remark",
        inputs={"said": {"source": "input", "input": slot}},
        input_slots={slot: TEXT if required else OPTIONAL},
    )
    assert isinstance(step.definition, ToolStepDefinition)
    return (await _added(content, project, step))[0]


async def _run(content: ContentModule, project: ProjectId) -> LogBuilder:
    """A Run's log as every start makes it: of its own project, bound to that one's content."""
    version = str(await content.project_content.latest_version(project))
    bindings = BINDINGS.model_copy(update={"content_version": version})
    return LogBuilder().started(workflow=False, project_id=str(project), bindings=bindings)


def _weighed(
    log: LogBuilder,
    step: str,
    said: JsonValue,
    *,
    by: int | None = None,
    outcome: TurnOutcome = TurnOutcome.COMPLETED,
    **changed: JsonValue,
) -> int:
    """The tool's ended run: what it was given to read, or read from the entry `by`, `None` for
    nothing, and its parameters, defaults filled in."""
    turn = TurnId.generate()
    asked = built_in_tool_request(turn, step_key="weigh", based_on_entry=1)
    use = ToolInputUse(
        input="said",
        source="input",
        selector_kind=None,
        selector_version=None,
        references_read=(),
        input_entry=by,
    )
    inputs = {} if said is None else {"said": tool_value(ValueKind.TEXT, said)}
    run = {"parameters": OWN | changed, "inputs": inputs}
    used = asked.versions_used.model_copy(update={"inputs": (use,) if inputs else ()})
    updated = {"step": step, "run": asked.run.model_copy(update=run), "versions_used": used}
    request = log.appended(asked.model_copy(update=updated))
    log.appended(tool_turn_finished(turn, request).model_copy(update={"outcome": outcome}))
    return request


def _read(log: LogBuilder, step: str, *wired: HumanStepInput, **values: JsonValue) -> int:
    """A person's answered step, each value given by hand; what it shows is another rendering."""
    request = log.human_step("read")
    inputs = wired + tuple(
        HumanStepInput(
            slot=slot,
            from_entry=None,
            part=None,
            text="Shown otherwise",
            value=ToolValueOutput(
                output_kind="value",
                value_kind=ValueKind.TEXT,
                value=value,
                digest=tool_value_digest(value),
            ),
        )
        for slot, value in values.items()
    )
    payload = log.entries[-1].payload.model_copy(update={"step": step, "inputs": inputs})
    log.entries[-1] = log.entries[-1].model_copy(update={"payload": payload})
    log.answered(request)
    return request


async def _save(
    content: ContentModule,
    project: ProjectId,
    log: LogBuilder,
    keep: dict[int, tuple[str, ...] | None],
) -> SavedWorkflow:
    """Each picked entry with the inputs it keeps, `None` for a pick made without `keep`."""
    picks = [
        WorkflowPick(entry, None, StepStart.ON_REQUEST, *(() if kept is None else (kept,)))
        for entry, kept in keep.items()
    ]
    return await _saving(log, project, content).save_as_workflow(
        log.thread_id,
        saved_at=log.entries[-1].number,
        picks=picks,
        name="Fictional weighing",
        description="",
        actor=AUTHOR,
    )


async def _offers(
    content: ContentModule, project: ProjectId, log: LogBuilder
) -> dict[int, SaveCandidate]:
    offer = await _saving(log, project, content).save_offer(log.thread_id)
    return {item.entry_number: item for item in offer.candidates}


def _named(candidate: SaveCandidate, *, keepable: bool) -> dict[str, JsonValue]:
    given = [item for item in candidate.given if item.keepable is keepable]
    return {item.planned.declaration.name: item.value for item in given}


async def test_the_values_named_are_stored_as_defaults_and_the_rest_stays_open(
    content_module: ContentModule,
) -> None:
    """For an agent's, a person's and a tool's step; `false` and 0 are values. The document is
    still asked for, and an optional input joins the list only for its default."""
    project = ProjectId.generate()
    (read,) = await _added(content_module, project, READ)
    mark, weigh = await _marking(content_module, project), await _scales(content_module, project)
    log = await _run(content_module, project)
    marked = _ran(log, mark)
    noted = _read(log, read, focus="The harbours", tone="stern", aside="In passing")
    weighed = _weighed(log, weigh, GIVEN, strict=False, limit=0, scale="very_coarse")

    offers = await _offers(content_module, project, log)
    saved = await _save(
        content_module,
        project,
        log,
        {
            marked: ("guide",),
            noted: ("aside", "tone"),
            weighed: ("strict", "limit", "scale"),
        },
    )

    assert _named(offers[marked], keepable=True) == {"guide": GIVEN}
    given = {"focus": "The harbours", "tone": "stern", "aside": "In passing"}
    assert _named(offers[noted], keepable=True) == given
    changed: dict[str, JsonValue] = {"strict": False, "limit": 0, "scale": "very_coarse"}
    assert _named(offers[weighed], keepable=True) == {"remark": GIVEN, **changed}
    served = [GivenValueBody.of(item, None) for item in offers[weighed].given]
    assert {body.name: (body.value, body.kind) for body in served} == {
        "remark": (GIVEN, "text"),
        "strict": ("false", "yes_no"),
        "limit": ("0", "text"),
        "scale": ("very_coarse", "choice"),
    }
    stored = await _stored(content_module, saved)
    assert [
        (at(item, "destination"), compact_json_text(at(item, "default")), at(item, "required"))
        for item in each(stored, "declared_inputs")
    ] == [
        ("mark.subject", "null", True),
        ("mark.guide", f'"{GIVEN}"', True),
        ("read.focus", "null", True),
        ("weigh.remark", "null", True),
        ("read.tone", '"stern"', True),
        ("read.aside", '"In passing"', False),
        ("weigh.limit", "0", False),
        ("weigh.scale", '"very_coarse"', False),
        ("weigh.strict", "false", False),
    ]


@pytest.mark.parametrize("keep", [None, ()], ids=["no-keep", "empty"])
async def test_a_save_that_keeps_nothing_stores_what_it_stored_before(
    content_module: ContentModule, keep: tuple[str, ...] | None
) -> None:
    project = ProjectId.generate()
    (read,) = await _added(content_module, project, READ)
    maybe = _person("Read a remark", {"aside": OPTIONAL}, _declared("aside", required=False))
    (optional,) = await _added(content_module, project, maybe)
    log = await _run(content_module, project)
    alone, open_one = _read(log, optional, aside=GIVEN), _read(log, read, focus=GIVEN, tone="stern")

    nothing_open = await _stored(
        content_module, await _save(content_module, project, log, {alone: keep})
    )
    one_open = await _stored(
        content_module, await _save(content_module, project, log, {open_one: keep})
    )

    assert isinstance(nothing_open, dict)
    assert "declared_inputs" not in nothing_open
    (asked,) = each(one_open, "declared_inputs")
    assert (at(asked, "destination"), at(asked, "default")) == ("read.focus", None)
    # One optional value alone is reason enough to store the list.
    kept = await _stored(
        content_module, await _save(content_module, project, log, {alone: ("aside",)})
    )
    (only,) = each(kept, "declared_inputs")
    assert (at(only, "destination"), at(only, "default")) == ("read.aside", GIVEN)


async def _refused(
    content: ContentModule,
    project: ProjectId,
    log: LogBuilder,
    entry: int,
    *keep: str,
    beside: Sequence[int] = (),
) -> DmwError:
    changes = content.project_change_sets
    before = await changes.list_change_sets(project, state=None, limit=50)
    with pytest.raises(DmwError) as refused:
        await _save(content, project, log, {**dict.fromkeys(beside), entry: keep})
    assert await changes.list_change_sets(project, state=None, limit=50) == before
    return refused.value


@pytest.mark.parametrize(
    ("text", "keepable"),
    [
        ("x" * 80, True),
        ("x" * 81, False),
        ("Two\nlines", False),
        ("One line and its end\n", False),
        (f"see {ItemId.generate()}, please", False),
        (f"at {'ab' * 20}", False),
        ("the key is fk-0123abcd here", False),
    ],
    ids=["80", "81", "two-lines", "ends-a-line", "an-id", "a-hash", "a-key"],
)
async def test_a_text_is_offered_and_kept_only_where_its_row_can_show_it_whole_and_unmarked(
    content_module: ContentModule, text: str, *, keepable: bool
) -> None:
    """In an optional slot and in a tool's parameter alike; the refusal never says the value."""
    project = ProjectId.generate()
    (read,) = await _added(content_module, project, READ)
    weigh = await _scales(content_module, project)
    log = await _run(content_module, project)
    noted, weighed = _read(log, read, aside=text), _weighed(log, weigh, GIVEN, unit=text)

    offers = await _offers(content_module, project, log)

    for entry, name in ((noted, "aside"), (weighed, "unit")):
        assert _named(offers[entry], keepable=keepable)[name] == text
        assert name not in _named(offers[entry], keepable=not keepable)
        if keepable:
            await _save(content_module, project, log, {entry: (name,)})
            continue
        error = await _refused(content_module, project, log, entry, name)
        assert error.code is ErrorCode.INVALID_VALUE
        assert (str(entry) in error.message, name in error.message) == (True, True)
        assert text not in f"{error.message} {error.details}"


async def test_what_the_step_takes_by_itself_or_never_as_a_plain_value_is_no_row(
    content_module: ContentModule,
) -> None:
    """A value equal to the step's own is neither offered nor called lost; a blank that replaces
    one is lost, and a blank for nothing is no value. A name with nothing to keep refuses the
    save beside a good one."""
    project = ProjectId.generate()
    item: JsonValue = {"accepts": ["item", "text"], "required": False}
    many: JsonValue = {"accepts": ["item_refs"], "required": False}
    holding = _person("Hold an item", {"item": item, "refs": many})
    read, hold = await _added(content_module, project, READ, holding)
    weigh = await _scales(content_module, project)
    log = await _run(content_module, project)
    noted = _read(log, read, focus=GIVEN, tone="plain", aside=" ")
    weighed = _weighed(log, weigh, GIVEN, unit="", limit="many")
    structured: JsonValue = {"kind": "artifact", "ref": None, "content": {"name": "A glossary"}}
    held = _read(log, hold, item=structured, refs=["The first", "The second"])

    offers = await _offers(content_module, project, log)

    assert [_named(offers[e], keepable=True) for e in (noted, weighed, held)] == [
        {"focus": GIVEN},
        {"remark": GIVEN},
        {},
    ]
    assert [list(_named(offers[e], keepable=False)) for e in (noted, weighed, held)] == [
        [],
        ["limit", "unit"],
        ["item", "refs"],
    ]
    names = {noted: ("tone", "aside"), weighed: ("limit", "unit"), held: ("item", "refs")}
    forged = [(entry, (name,)) for entry in names for name in names[entry]]
    for entry, keep in [*forged, (noted, ("focus", "x"))]:
        error = await _refused(content_module, project, log, entry, *keep)
        assert error.code is ErrorCode.INVALID_VALUE


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside-a-kept-value"])
async def test_a_required_slot_its_step_declares_optional_stays_refused(
    content_module: ContentModule, *, beside: bool
) -> None:
    """R-8: no list asks for it, and keeping its value or another's must not hide that. With a
    default of its step's own it is an input like any other."""
    project = ProjectId.generate()
    odd = _person(
        "Read an odd note",
        {"odd": TEXT, "even": TEXT, "aside": OPTIONAL},
        _declared("odd", required=False),
        _declared("even", required=False, default="plain"),
        _declared("aside", required=False),
    )
    write, step = await _added(content_module, project, WRITE, odd)
    log = await _run(content_module, project)
    written, notes = _answered(log, write)
    entry = _read(log, step, odd=GIVEN, even="stern", aside=GIVEN)

    offer = (await _offers(content_module, project, log))[entry]

    assert _named(offer, keepable=True) == {"aside": GIVEN, "even": "stern"}
    assert list(_named(offer, keepable=False)) == ["odd"]
    forged = await _refused(content_module, project, log, entry, "odd")
    assert forged.code is ErrorCode.INVALID_VALUE
    left = await _refused(
        content_module, project, log, entry, *(["aside", "even"] if beside else [])
    )
    assert left.code is ErrorCode.DEFINITION_INVALID
    wire = HumanStepInput(slot="odd", from_entry=notes, part=None, text=GIVEN, value=None)
    wired = _read(log, step, wire, even="stern", aside=GIVEN)
    keep = ("aside", "even") if beside else ()
    stored = await _stored(
        content_module,
        await _save(content_module, project, log, {written: None, wired: keep}),
    )
    assert isinstance(stored, dict)
    listed = each(stored.get("declared_inputs", []))
    assert sorted(str(at(item, "destination")) for item in listed) == [f"read_2.{n}" for n in keep]


async def test_a_kept_value_counts_among_the_sixty_inputs(content_module: ContentModule) -> None:
    """Beside sixty a save asks for, the document among them, one more is one too many."""
    project = ProjectId.generate()
    full = {f"part_{number}": TEXT for number in range(20)}
    wide, last = await _added(
        content_module,
        project,
        _person("Read twenty", full),
        _person("Read the last", {**dict(list(full.items())[:18]), "aside": OPTIONAL}),
    )
    mark = await _marking(content_module, project)
    log = await _run(content_module, project)
    picks: dict[int, tuple[str, ...] | None] = {_read(log, wide): None}
    picks[_read(log, wide)] = None
    picks[_ran(log, mark)] = None
    noted = _read(log, last, aside=GIVEN)

    at_sixty = await _save(content_module, project, log, picks | {noted: None})
    assert len(each(await _stored(content_module, at_sixty), "declared_inputs")) == 60
    with pytest.raises(DmwError) as refused:
        await _save(content_module, project, log, picks | {noted: ("aside",)})
    assert refused.value.details == {"field": "steps", "rule": "too_many_inputs"}
