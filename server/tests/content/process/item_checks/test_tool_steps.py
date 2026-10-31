"""Tool-step definition checks (processes.md P-1 to P-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.process.value_kinds import ValueKind
from tests.content.process.item_checks import support
from tests.content.process.test_process_item_formats import TOOL_FILE

if TYPE_CHECKING:
    from pydantic import JsonValue


SUBJECT_UNITS: Final[JsonValue] = {
    "source": "selector",
    "selector": {"kind": "subject_text", "version": 1, "scope": "document", "render": "plain"},
}


def test_a_tool_step_feeding_its_tool_exactly_is_valid() -> None:
    assert support.paths(support.step(support.tool_step())) == set()


@pytest.mark.parametrize(
    ("changes", "path"),
    [
        ({"tool": str(support.reference(99))}, "content.definition.tool"),
        ({"tool": str(support.PROMPT)}, "content.definition.tool"),
        ({"tool": "builtin:no_such_tool@1"}, "content.definition.tool"),
        ({"inputs": {}}, "content.definition.inputs"),
        (
            {"inputs": {"units": SUBJECT_UNITS, "extra": SUBJECT_UNITS}},
            "content.definition.inputs.extra",
        ),
        (
            {
                "inputs": {
                    "units": {
                        "source": "selector",
                        "selector": {
                            "kind": "competency_questions",
                            "version": 1,
                            "tags": [],
                            "include_sparql": False,
                        },
                    }
                }
            },
            "content.definition.inputs.units.selector",
        ),
        (
            {
                "inputs": {
                    "units": {
                        "source": "selector",
                        "selector": {
                            "kind": "label_list",
                            "version": 1,
                            "label_list": {"version": str(support.LABEL_LIST)},
                            "include_guidelines": False,
                            "include_examples": "none",
                        },
                    }
                }
            },
            "content.definition.inputs.units.selector",
        ),
        (
            {
                "inputs": {"units": {"source": "input", "input": "units"}},
                "input_slots": {"units": {"accepts": ["text_units", "text"], "required": True}},
            },
            "content.definition.input_slots.units.accepts",
        ),
        ({"parameters": {"no_such": True}}, "content.definition.parameters.no_such"),
        ({"parameters": {"case_sensitive": "yes"}}, "content.definition.parameters.case_sensitive"),
        (
            {
                "limits": {
                    "timeout_seconds": 999,
                    "memory_megabytes": None,
                    "output_megabytes": None,
                }
            },
            "content.definition.limits.timeout_seconds",
        ),
        (
            {"requirements": [{"capability": "telepathy", "equals": True}]},
            "content.definition.requirements",
        ),
    ],
)
def test_a_tool_step_that_breaks_a_rule_is_refused_at_its_path(
    changes: dict[str, JsonValue], path: str
) -> None:
    assert path in support.paths(support.step(support.tool_step(**changes)))


def _propose(output: str, kind: str = "artifact", item: JsonValue = "new") -> JsonValue:
    return {"output": output, "as": {"kind": kind, "item": item, "name": "Guideline"}, "title": "T"}


def test_a_tool_step_proposes_only_an_item_or_annotations_output_it_has() -> None:
    repository = support.Repository()
    item_tool = parse_tool(TOOL_FILE.encode()).content
    item_output = item_tool.model_copy(
        update={
            "outputs": {
                "guideline": item_tool.outputs["expanded"].model_copy(
                    update={"kind": ValueKind.ITEM}
                )
            }
        }
    )
    guideline_tool = repository.add(support.reference(10), item_output)
    proposing = support.tool_step(tool=str(guideline_tool), propose=_propose("guideline"))

    assert support.paths(support.step(proposing), repository) == set()
    assert "content.definition.propose.output" in support.paths(
        support.step(support.tool_step(propose=_propose("missing"))), repository
    )
    assert "content.definition.propose.output" in support.paths(
        support.step(support.tool_step(propose=_propose("expanded"))), repository
    )
    pinned_target = _propose("guideline", item={"item": str(support.reference(77).item_id)})
    assert "content.definition.propose.as.item" in support.paths(
        support.step(support.tool_step(tool=str(guideline_tool), propose=pinned_target)), repository
    )
    existing_target = _propose("guideline", item={"item": str(support.ARTIFACT_ITEM)})
    assert (
        support.paths(
            support.step(support.tool_step(tool=str(guideline_tool), propose=existing_target)),
            repository,
        )
        == set()
    )


def test_content_annotations_of_a_tool_must_be_proposed_as_an_artifact() -> None:
    repository = support.Repository()
    tool = parse_tool(TOOL_FILE.encode()).content
    annotating = repository.add(
        support.reference(11),
        tool.model_copy(
            update={
                "outputs": {
                    "marks": tool.outputs["expanded"].model_copy(
                        update={"kind": ValueKind.ANNOTATIONS}
                    )
                }
            }
        ),
    )

    assert "content.definition.propose" in support.paths(
        support.step(support.tool_step(tool=str(annotating))), repository
    )
    assert "content.definition.propose.as.kind" in support.paths(
        support.step(
            support.tool_step(tool=str(annotating), propose=_propose("marks", kind="label_list"))
        ),
        repository,
    )
    assert (
        support.paths(
            support.step(support.tool_step(tool=str(annotating), propose=_propose("marks"))),
            repository,
        )
        == set()
    )


def test_the_built_in_check_tool_takes_a_change_set_slot_and_reports() -> None:
    check = support.tool_step(
        tool="builtin:run_checks@1",
        inputs={"change_set": {"source": "input", "input": "change_set"}},
        input_slots={"change_set": {"accepts": ["change_set"], "required": True}},
    )

    assert support.paths(support.step(check)) == set()
