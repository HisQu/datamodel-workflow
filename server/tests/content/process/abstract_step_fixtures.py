"""ADR-0043's acceptance fixture (D10), in fictional test data: one skeleton "Develop a result"
with four abstract steps, bound by Annotation mode, Draft the questions, Modelling mode and an
extraction unit, and the reads its tests share. Every item is made up, none library content."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.definition_rules import definition_problems
from dmw.content.process.flattening import flatten_draft, flatten_workflow, tool_interface
from dmw.content.process.graph.item_classes import STEP_KIND_CLASSES
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import parse_tool
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.vocabulary_types import STEP_CLASS, WORKFLOW_CLASS
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.content.process.item_checks import support

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.declarations.step_declarations import StepDeclarations
    from dmw.content.process.flattening import FlatWorkflow
    from dmw.kernel.refs import VersionRef

TOOL_STEP_CLASS: Final = STEP_KIND_CLASSES["tool"].value
HUMAN_STEP_CLASS: Final = STEP_KIND_CLASSES["human"].value


def _tool_file(
    number: int, inputs: dict[str, str], outputs: dict[str, str], extra: str = ""
) -> bytes:
    """A fictional item tool: each input accepts one kind, each output gives one."""
    lines = [
        "// /// dmw-tool",
        '// format = "dmw-tool/1"',
        f'// item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8{number:03x}"',
        f'// name = "fictional_tool_{number}"',
        '// description = "A fictional tool."',
        '// runtime = "node"',
        '// model_use = "none"',
        "//",
    ]
    for name, kind in inputs.items():
        lines += [f"// [inputs.{name}]", f'// accepts = ["{kind}"]', "// required = false", "//"]
    lines.append(extra)
    for name, kind in outputs.items():
        lines += [f"// [outputs.{name}]", f'// kind = "{kind}"', "//"]
    lines += [
        "// [limits]",
        "// timeout_seconds = 120",
        "// memory_megabytes = 256",
        "// output_megabytes = 64",
        "// ///",
        'import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";',
        "",
    ]
    return "\n".join(line for line in lines if line != "").encode()


def _tool_step(
    tool: VersionRef, slots: dict[str, tuple[str, bool]], name: str = "Fictional tool step"
) -> dict[str, JsonValue]:
    return support.tool_step(
        name=name,
        tool=str(tool),
        inputs={slot: {"source": "input", "input": slot} for slot in slots},
        input_slots={
            slot: {"accepts": [kind], "required": required}
            for slot, (kind, required) in slots.items()
        },
    )


def _producer(output: dict[str, JsonValue], **slots: tuple[str, bool]) -> dict[str, JsonValue]:
    """An agent step that reads the subject, a label list and the given slots."""
    submit = "submit_annotations" if output["kind"] == "annotations" else "submit_instance_data"
    return support.agent_step(
        placeholders={
            "document": {
                "source": "selector",
                "selector": {
                    "kind": "subject_text",
                    "version": 1,
                    "scope": "document",
                    "render": "plain",
                },
            },
            "labels": {
                "source": "selector",
                "selector": {
                    "kind": "label_list",
                    "version": 1,
                    "label_list": {"version": str(support.LABEL_LIST)},
                    "include_examples": "none",
                    "include_guidelines": False,
                },
            },
            **{slot: {"source": "input", "input": slot} for slot in slots},
        },
        inputs={
            slot: {"accepts": [kind], "required": required}
            for slot, (kind, required) in slots.items()
        },
        tools={"dmw": ["read_skill", submit], "item_tools": [], "skill_servers": []},
        output=output,
    )


def _review(accepts: list[JsonValue], name: str = "Review the result") -> dict[str, JsonValue]:
    return {
        "kind": "human",
        "name": name,
        "description": "",
        "instructions": "Check the fictional result.",
        "inputs": {"input": {"accepts": accepts, "required": True}},
        "response": {"kind": "review_output", "input": "input", "comment": "optional"},
    }


INTENT_STEP_DEFINITION: Final[dict[str, JsonValue]] = {
    "kind": "human",
    "name": "Describe the request",
    "description": "",
    "instructions": "Describe the fictional request.",
    "inputs": {},
    "response": {"kind": "text"},
}

ANNOTATIONS_OUTPUT: Final[dict[str, JsonValue]] = {
    "kind": "annotations",
    "label_list_placeholder": "labels",
    "required": True,
    "destination": "knowledge_data",
}


def use(key: str, step: VersionRef, **wires: tuple[str, str]) -> JsonValue:
    return {
        "key": key,
        "step": str(step),
        "role": "main",
        "start": "automatic",
        "input_bindings": {slot: {"from_step": s, "part": p} for slot, (s, p) in wires.items()},
    }


def abstract(
    key: str,
    accepts: list[JsonValue],
    *,
    required: bool = True,
    role: str = "main",
    **wires: tuple[str, str],
) -> JsonValue:
    return {
        "key": key,
        "accepts": accepts,
        "required": required,
        "role": role,
        "start": "automatic",
        "input_bindings": {slot: {"from_step": s, "part": p} for slot, (s, p) in wires.items()},
        "label": key.capitalize(),
        "description": "",
    }


def nest(
    key: str,
    workflow: VersionRef,
    definitions: Mapping[str, VersionRef | JsonValue] | None = None,
    wires: dict[str, tuple[str, str]] | None = None,
) -> JsonValue:
    entry: dict[str, JsonValue] = {"key": key, "workflow": str(workflow), "role": "main"}
    if definitions:
        entry["definitions"] = {
            name: {"definition": str(bound)} if not isinstance(bound, dict) else bound
            for name, bound in definitions.items()
        }
    if wires:
        entry["input_bindings"] = {
            name: {"from_step": s, "part": p} for name, (s, p) in wires.items()
        }
    return entry


def workflow(
    name: str,
    steps: list[JsonValue],
    exports: dict[str, tuple[str, str]] | None = None,
    **fields: JsonValue,
) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": name,
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": steps,
            "exports": {
                name: {"from_step": s, "part": p} for name, (s, p) in (exports or {}).items()
            },
            "derived_from": None,
            **fields,
        }
    )


def declared(name: str, destination: str, accepts: str, default: JsonValue = None) -> JsonValue:
    """A stored declared input; `accepts` a value kind's short name, or `integer`."""
    reference = (
        TypeRef(type=BaseType.INTEGER.value)
        if accepts == "integer"
        else TypeRef.of_stored(ValueKind(accepts))
    )
    entry: dict[str, JsonValue] = {
        "name": name,
        "accepts": [reference.model_dump(mode="json")],
        "required": False,
        "label": name.capitalize(),
        "description": "",
        "destination": destination,
    }
    if default is not None:
        entry["default"] = default
    return entry


SKELETON_STEPS: Final[list[JsonValue]] = [
    abstract("examples", [WORKFLOW_CLASS], required=False, role="input"),
    abstract("produce", [STEP_CLASS, WORKFLOW_CLASS], examples=("examples", "examples")),
    abstract("check", [TOOL_STEP_CLASS, WORKFLOW_CLASS], candidate=("produce", "result")),
    abstract("review", [HUMAN_STEP_CLASS], input=("produce", "result")),
]
SKELETON_EXPORTS: Final = {
    "result": ("review", "result"),
    "report": ("check", "report"),
    "comment": ("review", "comment"),
}


class Fixture:
    """Every fictional item of the acceptance case, pinned in one repository."""

    def __init__(self) -> None:
        self.repository = support.Repository()
        add = self.add
        rank_tool = add(
            100,
            parse_tool(
                _tool_file(
                    100,
                    {},
                    {"examples": "text"},
                    '// [parameters.count]\n// type = "integer"\n// default = 4\n//',
                )
            ).content,
        )
        check_tool = add(
            101,
            parse_tool(
                _tool_file(101, {"candidate": "annotations"}, {"report": "check_report"})
            ).content,
        )
        extraction_check_tool = add(
            102,
            parse_tool(
                _tool_file(102, {"candidate": "instance_data"}, {"report": "check_report"})
            ).content,
        )
        map_tool = add(103, parse_tool(_tool_file(103, {}, {"result": "instance_data"})).content)
        text_tool = add(104, parse_tool(_tool_file(104, {}, {"result": "text"})).content)
        save_tool = add(
            105,
            parse_tool(_tool_file(105, {"annotations": "annotations"}, {"saved": "text"})).content,
        )

        self.rank = add(
            110,
            support.step(
                support.tool_step(name="Rank", tool=str(rank_tool), inputs={}, input_slots={})
            ),
        )
        self.check = add(
            111, support.step(_tool_step(check_tool, {"candidate": ("annotations", True)}))
        )
        self.extraction_check = add(
            112,
            support.step(_tool_step(extraction_check_tool, {"candidate": ("instance_data", True)})),
        )
        self.map_by_rules = add(113, support.step(_tool_step(map_tool, {}, name="Map by rules")))
        self.text_tool_step = add(114, support.step(_tool_step(text_tool, {}, name="Write text")))
        self.save = add(
            115, support.step(_tool_step(save_tool, {"annotations": ("annotations", True)}))
        )
        self.annotate = add(
            120,
            support.step(
                _producer(ANNOTATIONS_OUTPUT, examples=("text", False), intent=("text", False))
            ),
        )
        self.draft = add(
            121,
            support.step(
                _producer(
                    ANNOTATIONS_OUTPUT,
                    examples=("text", False),
                    intent=("text", True),
                    annotations=("annotations", False),
                )
            ),
        )
        self.draft_needing_examples = add(
            122, support.step(_producer(ANNOTATIONS_OUTPUT, examples=("text", True)))
        )
        self.extract = add(
            123,
            support.step(
                _producer({"kind": "instance_data", "required": True}, examples=("text", False))
            ),
        )
        self.review = add(130, support.step(_review(["annotations"])))
        self.extraction_review = add(131, support.step(_review(["instance_data"])))
        self.wide_review = add(132, support.step(_review(["annotations", "instance_data"])))
        self.intent = add(133, support.step(INTENT_STEP_DEFINITION))
        self.talk = add(
            134,
            support.step(
                {
                    "kind": "talk",
                    "name": "Talk with the agent",
                    "description": "",
                    "prompt": str(support.PROMPT),
                }
            ),
        )

        self.examples = add(
            140,
            workflow(
                "Select similar examples",
                [use("rank", self.rank)],
                {"examples": ("rank", "examples")},
                declared_inputs=[declared("count", "rank.count", "integer")],
            ),
        )
        self.skeleton = add(141, workflow("Develop a result", SKELETON_STEPS, SKELETON_EXPORTS))
        self.annotation_mode = add(
            142,
            workflow(
                "Annotation mode",
                [
                    nest(
                        "develop",
                        self.skeleton,
                        {
                            "examples": self.examples,
                            "produce": self.annotate,
                            "check": self.check,
                            "review": self.review,
                        },
                    ),
                    use("save_annotations", self.save, annotations=("develop", "result")),
                ],
                {"report": ("develop", "report"), "annotations": ("develop", "result")},
                declared_inputs=[declared("count", "develop.examples.rank.count", "integer", 5)],
            ),
        )
        self.draft_questions = add(
            143,
            workflow(
                "Draft the questions",
                [
                    nest(
                        "develop",
                        self.skeleton,
                        {"produce": self.draft, "check": self.check, "review": self.review},
                    )
                ],
                {"questions": ("develop", "result")},
                declared_inputs=[
                    declared("intent", "develop.produce.intent", "text"),
                    declared("annotations", "develop.produce.annotations", "annotations"),
                ],
            ),
        )
        self.modelling_mode = add(
            144,
            workflow(
                "Modelling mode",
                [
                    use("intent", self.intent),
                    nest("annotation", self.annotation_mode),
                    nest(
                        "questions",
                        self.draft_questions,
                        wires={
                            "intent": ("intent", "comment"),
                            "annotations": ("annotation", "annotations"),
                        },
                    ),
                    nest(
                        "develop",
                        self.skeleton,
                        {
                            "examples": self.examples,
                            "produce": self.annotate,
                            "check": self.check,
                            "review": self.review,
                        },
                    ),
                ],
                declared_inputs=[declared("count", "develop.examples.rank.count", "integer", 3)],
                outcome_conditions=[
                    {"kind": "check_passes", "step": "annotation", "part": "report"}
                ],
            ),
        )
        self.competency_questions = add(
            145,
            workflow(
                "Competency questions",
                [
                    use("intent", self.intent),
                    nest(
                        "questions", self.draft_questions, wires={"intent": ("intent", "comment")}
                    ),
                ],
            ),
        )

    def add(self, number: int, content: object) -> VersionRef:
        return self.repository.add(support.reference(number), content)  # type: ignore[arg-type]

    def extraction_unit(self, producer: VersionRef, number: int = 150) -> VersionRef:
        """The skeleton bound for extraction: a check that takes only extraction results."""
        return self.add(
            number,
            workflow(
                "Extract one unit",
                [
                    nest(
                        "develop",
                        self.skeleton,
                        {
                            "produce": producer,
                            "check": self.extraction_check,
                            "review": self.extraction_review,
                        },
                    )
                ],
                {"result": ("develop", "result")},
            ),
        )


def flat_of(items: Fixture, reference: VersionRef) -> FlatWorkflow:
    return flatten_workflow(reference, items.repository.read, maximum_depth=3)


def problems_of(items: Fixture, content: WorkflowContent) -> dict[str, str]:
    """Each path with its problems' messages, joined."""
    found: dict[str, str] = {}
    for problem in definition_problems(content, "content", items.repository.context()):
        found[problem.path] = " | ".join(filter(None, (found.get(problem.path), problem.message)))
    return found


def content_of(items: Fixture, reference: VersionRef) -> WorkflowContent:
    content = items.repository.read(reference)
    assert isinstance(content, WorkflowContent)
    return content


def refusal_of(items: Fixture, content: WorkflowContent) -> str:
    with pytest.raises(DmwError) as refused:
        flatten_draft(content, items.repository.read, maximum_depth=3)
    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    return refused.value.message


def declarations_of(items: Fixture, flat: FlatWorkflow) -> dict[str, StepDeclarations]:
    read, catalogue = items.repository.read, items.repository.context().catalogue
    return {
        step.key: step_declarations(
            step.definition, tool_interface(step.definition, read, catalogue)
        )
        if isinstance(step.definition, ToolStepDefinition)
        else step_declarations(step.definition, None)
        for step in flat.steps
    }
