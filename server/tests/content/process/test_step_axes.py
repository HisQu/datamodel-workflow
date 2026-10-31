"""Johannes's two step axes (30 Oct 11:35; "Yes", 14:20; WD-1+3). A placement whose step
takes an open input, one a person must give, needs a person; one whose inputs are all
covered, by defaults, by earlier steps' outputs or by the Thread's data, doesn't. A person
step always needs one, for its answer. Apart from that, an LLM carries out part of the step
or none does. Module B derives both from the placement; a run doesn't change them.
Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, get_args

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.input_sources import NOTHING_RAN, WiringFacts, step_plans
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.declarations.step_axes import KIND_AXES
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.steps import StepContent, StepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import parse_tool
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import StepStart, WorkflowRole
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import REVIEW_STEP, proposal_step
from tests.content.process.test_process_item_formats import TOOL_FILE, embedding_tool_file
from tests.threads.process_support import tool_step

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.declarations.input_sources import StepPlan
    from dmw.content.process.tools import ToolInterface

TYPES: Final = core_types()
PROMPT: Final = f"{ItemId.generate()}@{'b' * 40}"
TOOL: Final = f"{ItemId.generate()}@{'d' * 40}"
FEEDBACK: Final = InputDeclaration(
    name="feedback",
    accepts=(TypeRef.of_stored(ValueKind.TEXT),),
    required=True,
    label="Feedback",
    description="",
)
# Asks for required feedback, a text a placeholder reads.
DRAFT: Final = proposal_step(PROMPT).definition.model_copy(update={"declared_inputs": (FEEDBACK,)})
ANNOTATE: Final = proposal_step(PROMPT).definition
REVIEW: Final = REVIEW_STEP.definition
# Runs a tool on the Thread's subject; its `case_sensitive` parameter has a default.
EXPAND: Final = tool_step(TOOL).definition
EXPAND_TOOL: Final = parse_tool(TOOL_FILE.encode()).content.interface()
# The same tool with no default for `case_sensitive`: the parameter is an open input.
OPEN_TOOL: Final = parse_tool(
    TOOL_FILE.replace("// default = false\n", "").encode()
).content.interface()
TALK: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {"kind": "talk", "name": "Talk", "description": "", "prompt": PROMPT},
    }
).definition


def _flat(*steps: tuple[str, StepDefinition, dict[str, tuple[str, str]]]) -> FlatWorkflow:
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    return FlatWorkflow(
        workflow=reference,
        steps=tuple(
            FlatStep(
                key=key,
                step=reference,
                definition=definition,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType(wires),
                enclosing=(),
            )
            for key, definition, wires in steps
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        outcome_conditions=None,
    )


def _plans(
    flat: FlatWorkflow,
    *,
    tool: ToolInterface | None = None,
    facts: WiringFacts = NOTHING_RAN,
    defaults: dict[str, JsonValue] | None = None,
) -> dict[str, StepPlan]:
    declarations = {
        step.key: step_declarations(
            step.definition, tool if isinstance(step.definition, ToolStepDefinition) else None
        )
        for step in flat.steps
    }
    plans = step_plans(flat, declarations, defaults or {}, facts, types=TYPES)
    return {plan.key: plan for plan in plans}


def _asks_person(plan: StepPlan, name: str) -> bool:
    (item,) = [item for item in plan.inputs if item.declaration.name == name]
    return item.asks_person


def test_a_required_input_nothing_covers_needs_a_person() -> None:
    plan = _plans(_flat(("draft", DRAFT, {})))["draft"]

    assert plan.person_inputs == ("feedback",)
    assert plan.needs_person
    assert _asks_person(plan, "feedback")


@pytest.mark.parametrize(
    ("step", "tool", "default"),
    [
        pytest.param(DRAFT, None, "", id="empty text"),
        pytest.param(EXPAND, OPEN_TOOL, False, id="false"),
    ],
)
def test_a_default_covers_an_input_also_when_it_is_false_or_empty(
    step: StepDefinition, tool: ToolInterface | None, default: JsonValue
) -> None:
    open_input = "feedback" if tool is None else "case_sensitive"
    flat = _flat(("step", step, {}))
    assert _plans(flat, tool=tool)["step"].person_inputs == (open_input,)

    covered = _plans(flat, tool=tool, defaults={f"step.{open_input}": default})["step"]

    assert covered.person_inputs == ()
    assert not covered.needs_person


def test_an_earlier_steps_output_covers_the_input_it_is_wired_to() -> None:
    plans = _plans(
        _flat(("annotate", ANNOTATE, {}), ("draft", DRAFT, {"feedback": ("annotate", "result")}))
    )

    assert plans["draft"].person_inputs == ()
    assert not plans["draft"].needs_person


def test_the_threads_data_covers_what_a_step_reads_of_it() -> None:
    """External data: the tool step reads the Thread's subject, which no person types in."""
    plan = _plans(_flat(("expand", EXPAND, {})), tool=EXPAND_TOOL)["expand"]

    assert [item.declaration.name for item in plan.inputs if not item.takes_value] == ["subject"]
    assert plan.person_inputs == ()
    assert not plan.needs_person


def test_a_person_step_needs_a_person_with_every_input_wired() -> None:
    plans = _plans(
        _flat(
            ("annotate", ANNOTATE, {}), ("review", REVIEW, {"annotations": ("annotate", "result")})
        )
    )

    assert plans["review"].person_inputs == ()
    assert plans["review"].needs_person


def test_a_step_keeps_its_axis_while_a_run_fills_its_inputs() -> None:
    """What still asks a person is the run's (`asks_person`); the axis is the placement's."""
    given = WiringFacts(values={"draft.feedback": "Three fictional remarks."})
    plan = _plans(_flat(("draft", DRAFT, {})), facts=given)["draft"]

    assert not _asks_person(plan, "feedback")
    assert plan.person_inputs == ("feedback",)
    assert plan.needs_person


@pytest.mark.parametrize(
    ("step", "tool", "uses_llm"),
    [
        pytest.param(ANNOTATE, None, True, id="agent"),
        pytest.param(TALK, None, True, id="talk"),
        pytest.param(REVIEW, None, False, id="person"),
        pytest.param(EXPAND, EXPAND_TOOL, False, id="tool"),
        pytest.param(
            EXPAND,
            parse_tool(embedding_tool_file().encode()).content.interface(),
            False,
            id="embedding tool",
        ),
        pytest.param(EXPAND, None, None, id="tool that does not resolve"),
    ],
)
def test_an_llm_carries_out_agent_and_talk_steps_and_no_tool_today(
    step: StepDefinition,
    tool: ToolInterface | None,
    uses_llm: bool | None,  # noqa: FBT001 - a table column
) -> None:
    """An embedding model is no LLM; an unresolved tool says nothing, never a guessed no."""
    assert step_declarations(step, tool).uses_llm is uses_llm


def test_a_steps_plan_says_whether_an_llm_carries_it_out() -> None:
    plans = _plans(
        _flat(
            ("annotate", ANNOTATE, {}), ("review", REVIEW, {"annotations": ("annotate", "result")})
        )
    )

    assert (plans["annotate"].uses_llm, plans["review"].uses_llm) == (True, False)


def test_every_step_kind_says_what_it_implies_on_both_axes() -> None:
    """A new step kind needs its own answer in the one table the planner, `uses_llm` and the
    web app read (WD-1+3): which axis values its kind's mark already says."""
    (union, *_) = get_args(StepDefinition.__value__)
    kinds = {get_args(member.model_fields["kind"].annotation)[0] for member in get_args(union)}

    assert set(KIND_AXES) == kinds
