"""The rules across process items (processes.md P-1 to P-3, P-7, P-8, P-13; W-12) and
flattening a Workflow version (P-13): every rule passes for a valid definition and is
reported, at its path, for one that breaks it. Pure; fictional content only."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.definition_rules import (
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skills import SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import parse_tool
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import WorkflowContent, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.content.process.test_process_item_formats import TOOL_FILE

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.definition_files import ProcessContent


def _reference(number: int) -> VersionRef:
    return VersionRef(
        item_id=ItemId.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8{number:03x}"),
        version=GitObjectId(f"{number:040x}"),
    )


TOOL: Final = _reference(1)
PROMPT: Final = _reference(2)
SKILL: Final = _reference(3)
ARTIFACT_ITEM: Final = _reference(4).item_id
LABEL_LIST: Final = _reference(5)


class _Repository:
    """Pinned versions by reference, and which items exist."""

    def __init__(self) -> None:
        self.items: dict[VersionRef, tuple[ProjectItemKind, ProcessContent | None]] = {
            TOOL: (ProjectItemKind.TOOL, parse_tool(TOOL_FILE.encode()).content),
            PROMPT: (
                ProjectItemKind.PROMPT,
                PromptContent(kind="prompt", name="Annotate", text="Annotate {document}."),
            ),
            SKILL: (
                ProjectItemKind.SKILL,
                SkillContent(
                    kind="skill",
                    name="ontology-lookup",
                    description="Look terms up.",
                    files=(),
                    body="# Lookup\n",
                ),
            ),
            LABEL_LIST: (ProjectItemKind.LABEL_LIST, None),
        }

    def add(self, reference: VersionRef, content: ProcessContent) -> VersionRef:
        self.items[reference] = (content.item_kind, content)
        return reference

    def context(self, *, depth: int = 3) -> DefinitionContext:
        return DefinitionContext(
            resolve=self.resolve,
            item_exists=lambda kind, item_id: (
                kind is ProjectItemKind.ARTIFACT and item_id == ARTIFACT_ITEM
            ),
            catalogue=ThreadsStepCatalogue(),
            maximum_workflow_depth=depth,
        )

    def resolve(self, reference: VersionRef) -> ResolvedItem | None:
        found = self.items.get(reference)
        return ResolvedItem(kind=found[0], definition=found[1]) if found is not None else None

    def read(self, reference: VersionRef) -> ProcessContent | None:
        found = self.items.get(reference)
        return found[1] if found is not None else None


SUBJECT_UNITS: Final[JsonValue] = {
    "source": "selector",
    "selector": {"kind": "subject_text", "version": 1, "scope": "document", "render": "plain"},
}


def _tool_step(**changes: JsonValue) -> dict[str, JsonValue]:
    return {
        "kind": "tool",
        "name": "Expand abbreviations",
        "description": "",
        "tool": str(TOOL),
        "inputs": {
            "units": {
                "source": "selector",
                "selector": {
                    "kind": "subject_text",
                    "version": 1,
                    "scope": "document",
                    "render": "plain",
                },
            }
        },
        "input_slots": {},
        "parameters": {},
        "propose": None,
        "requirements": [],
        "limits": None,
        **changes,
    }


def _step(definition: dict[str, JsonValue]) -> StepContent:
    return StepContent.model_validate({"kind": "step", "definition": definition})


def _paths(content: ProcessContent, repository: _Repository | None = None) -> set[str]:
    context = (repository or _Repository()).context()
    return {problem.path for problem in definition_problems(content, "content", context)}


# ------------------------------------------------------------------ tool steps


def test_a_tool_step_feeding_its_tool_exactly_is_valid() -> None:
    assert _paths(_step(_tool_step())) == set()


@pytest.mark.parametrize(
    ("changes", "path"),
    [
        ({"tool": str(_reference(99))}, "content.definition.tool"),
        ({"tool": str(PROMPT)}, "content.definition.tool"),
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
                            "label_list": {"version": str(LABEL_LIST)},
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
    assert path in _paths(_step(_tool_step(**changes)))


def _propose(output: str, kind: str = "artifact", item: JsonValue = "new") -> JsonValue:
    return {"output": output, "as": {"kind": kind, "item": item, "name": "Guideline"}, "title": "T"}


def test_a_tool_step_proposes_only_an_item_or_annotations_output_it_has() -> None:
    repository = _Repository()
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
    guideline_tool = repository.add(_reference(10), item_output)
    proposing = _tool_step(tool=str(guideline_tool), propose=_propose("guideline"))

    assert _paths(_step(proposing), repository) == set()
    assert "content.definition.propose.output" in _paths(
        _step(_tool_step(propose=_propose("missing"))), repository
    )
    assert "content.definition.propose.output" in _paths(
        _step(_tool_step(propose=_propose("expanded"))), repository
    )
    pinned_target = _propose("guideline", item={"item": str(_reference(77).item_id)})
    assert "content.definition.propose.as.item" in _paths(
        _step(_tool_step(tool=str(guideline_tool), propose=pinned_target)), repository
    )
    existing_target = _propose("guideline", item={"item": str(ARTIFACT_ITEM)})
    assert (
        _paths(_step(_tool_step(tool=str(guideline_tool), propose=existing_target)), repository)
        == set()
    )


def test_content_annotations_of_a_tool_must_be_proposed_as_an_artifact() -> None:
    repository = _Repository()
    tool = parse_tool(TOOL_FILE.encode()).content
    annotating = repository.add(
        _reference(11),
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

    assert "content.definition.propose" in _paths(
        _step(_tool_step(tool=str(annotating))), repository
    )
    assert "content.definition.propose.as.kind" in _paths(
        _step(_tool_step(tool=str(annotating), propose=_propose("marks", kind="label_list"))),
        repository,
    )
    assert (
        _paths(_step(_tool_step(tool=str(annotating), propose=_propose("marks"))), repository)
        == set()
    )


def test_the_built_in_check_tool_takes_a_change_set_slot_and_reports() -> None:
    check = _tool_step(
        tool="builtin:run_checks@1",
        inputs={"change_set": {"source": "input", "input": "change_set"}},
        input_slots={"change_set": {"accepts": ["change_set"], "required": True}},
    )

    assert _paths(_step(check)) == set()


# ------------------------------------------------------------------ few-shot examples


EXAMPLE: Final = _reference(6)


def _examples_selector(examples: JsonValue) -> JsonValue:
    return {
        "source": "selector",
        "selector": {
            "kind": "few_shot_examples",
            "version": 1,
            "examples": examples,
            "maximum_examples": 3,
            "include_notes": True,
        },
    }


def _examples_repository() -> _Repository:
    repository = _Repository()
    repository.items[EXAMPLE] = (ProjectItemKind.FEW_SHOT_EXAMPLE, None)
    repository.add(
        PROMPT,
        PromptContent(kind="prompt", name="Model", text="Model {document} like {examples}."),
    )
    return repository


def _examples_step(examples: JsonValue, inputs: JsonValue | None = None) -> StepContent:
    placeholders = _agent_step()["placeholders"]
    assert isinstance(placeholders, dict)
    return _step(
        _agent_step(
            placeholders={**placeholders, "examples": _examples_selector(examples)},
            inputs=inputs or {},
        )
    )


def test_ranked_few_shot_examples_name_an_item_refs_input_of_the_step() -> None:
    """vector-search.md V-7: the ranking an earlier step recorded fills the selector."""
    repository = _examples_repository()
    ranked: JsonValue = {"source": "ranking", "input": "similar"}
    path = "content.definition.placeholders.examples.selector.examples.input"

    takes_refs: JsonValue = {"similar": {"accepts": ["item_refs"], "required": False}}
    assert _paths(_examples_step(ranked, takes_refs), repository) == set()
    assert path in _paths(_examples_step(ranked), repository)
    takes_text: JsonValue = {"similar": {"accepts": ["text"], "required": False}}
    assert path in _paths(_examples_step(ranked, takes_text), repository)


def test_pinned_few_shot_examples_must_be_few_shot_examples() -> None:
    repository = _examples_repository()
    assert (
        _paths(
            _examples_step({"source": "items", "items": [{"version": str(EXAMPLE)}]}), repository
        )
        == set()
    )
    assert "content.definition.placeholders.examples.selector.examples.items.0" in _paths(
        _examples_step({"source": "items", "items": [{"version": str(PROMPT)}]}), repository
    )
    assert _paths(_examples_step({"source": "tags", "tags": ["modelling"]}), repository) == set()


def test_a_tool_input_takes_tagged_examples_as_text_units_but_no_ranking() -> None:
    tagged = _step(
        _tool_step(inputs={"units": _examples_selector({"source": "tags", "tags": ["x"]})})
    )
    assert _paths(tagged) == set()
    ranked = _step(
        _tool_step(
            inputs={"units": _examples_selector({"source": "ranking", "input": "similar"})},
        )
    )
    assert "content.definition.inputs.units.selector.examples" in _paths(ranked)


# ------------------------------------------------------------------ agent steps, skills


def _agent_step(**changes: JsonValue) -> dict[str, JsonValue]:
    return {
        "kind": "agent",
        "name": "Annotate",
        "description": "",
        "prompt": str(PROMPT),
        "placeholders": {
            "document": {
                "source": "selector",
                "selector": {
                    "kind": "subject_text",
                    "version": 1,
                    "scope": "document",
                    "render": "plain",
                },
            }
        },
        "inputs": {},
        "skills": [{"skill": str(SKILL), "use": "requested"}],
        "tools": {"dmw": ["read_skill"], "item_tools": [], "skill_servers": []},
        "output": {"kind": "text"},
        "session": {"mode": "thread"},
        "context_compaction": {"method": "none", "version": 1, "parameters": {}},
        "requirements": [{"capability": "tools", "equals": True}],
        "limits": None,
        **changes,
    }


def test_a_tool_only_selector_is_refused_in_an_agent_prompt_placeholder() -> None:
    """Spec: S2 eligibility design rejects the live accepted_instance_data@1 witness."""
    content = _step(
        _agent_step(
            placeholders={
                "document": {
                    "source": "selector",
                    "selector": {"kind": "accepted_instance_data", "version": 1},
                }
            }
        )
    )
    problems = definition_problems(content, "content", _Repository().context())
    assert [(problem.path, problem.message) for problem in problems] == [
        (
            "content.definition.placeholders.document.selector",
            "'accepted_instance_data' is a tool input, not an agent prompt placeholder.",
        )
    ]


def test_an_agent_step_pins_skills_and_item_tools_of_their_kinds() -> None:
    assert _paths(_step(_agent_step())) == set()
    assert "content.definition.skills.0.skill" in _paths(
        _step(_agent_step(skills=[{"skill": str(PROMPT), "use": "offered"}]))
    )
    assert "content.definition.tools.item_tools.0" in _paths(
        _step(
            _agent_step(
                tools={"dmw": ["read_skill"], "item_tools": [str(SKILL)], "skill_servers": []}
            )
        )
    )


def test_an_agent_step_with_skills_requires_the_tools_capability() -> None:
    with pytest.raises(ValueError, match="'tools'"):
        _step(_agent_step(requirements=[]))


def test_a_skill_bundles_pinned_tools_and_existing_artifacts() -> None:
    def skill(files: list[JsonValue]) -> SkillContent:
        return SkillContent.model_validate(
            {
                "kind": "skill",
                "name": "lookup",
                "description": "Look up.",
                "files": files,
                "body": "",
            }
        )

    valid = skill(
        [
            {"path": "scripts/expand.mjs", "tool": str(TOOL)},
            {"path": "references/guide.md", "artifact": {"item": str(ARTIFACT_ITEM)}},
        ]
    )
    assert _paths(valid) == set()
    assert "content.files.0.tool" in _paths(skill([{"path": "scripts/x.mjs", "tool": str(PROMPT)}]))
    assert "content.files.0.artifact.item" in _paths(
        skill([{"path": "references/x.md", "artifact": {"item": str(_reference(50).item_id)}}])
    )


# ------------------------------------------------------------------ Workflows and flattening


def _workflow(steps: list[JsonValue], exports: JsonValue | None = None) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Fictional",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": steps,
            "exports": exports or {},
            "derived_from": None,
        }
    )


def _pipeline(repository: _Repository) -> tuple[VersionRef, VersionRef]:
    """`prepare` (expand, exports `expanded`) and `main`, which uses it as an input and
    feeds the export into a tool step with a slot."""
    expand = repository.add(_reference(20), _step(_tool_step()))
    prepare = repository.add(
        _reference(21),
        _workflow(
            [
                {
                    "key": "expand",
                    "step": str(expand),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
            {"expanded": {"from_step": "expand", "part": "expanded"}},
        ),
    )
    reexpand = repository.add(
        _reference(22),
        _step(
            _tool_step(
                inputs={"units": {"source": "input", "input": "units"}},
                input_slots={"units": {"accepts": ["text_units"], "required": True}},
            )
        ),
    )
    main = repository.add(
        _reference(23),
        _workflow(
            [
                {"key": "prepare", "workflow": str(prepare), "role": "input"},
                {
                    "key": "again",
                    "step": str(reexpand),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {"units": {"from_step": "prepare", "part": "expanded"}},
                },
            ]
        ),
    )
    return prepare, main


def test_a_workflow_binds_a_sub_workflow_export_like_a_part() -> None:
    repository = _Repository()
    _prepare, main = _pipeline(repository)
    workflow = repository.read(main)
    assert isinstance(workflow, WorkflowContent)

    assert _paths(workflow, repository) == set()
    broken = copy.deepcopy(workflow.model_dump(mode="json"))
    broken["steps"][1]["input_bindings"]["units"]["part"] = "nothing"
    assert "content.steps.1.input_bindings.units.part" in _paths(
        WorkflowContent.model_validate(broken), repository
    )
    assert "content.exports.missing.part" in _paths(
        _workflow(
            [
                {
                    "key": "x",
                    "step": str(_reference(20)),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
            {"missing": {"from_step": "x", "part": "nothing"}},
        ),
        repository,
    )


def test_flattening_prefixes_inner_keys_resolves_exports_and_inherits_input_roles() -> None:
    repository = _Repository()
    _prepare, main = _pipeline(repository)

    flat = flatten_workflow(main, repository.read, maximum_depth=3)

    assert [step.key for step in flat.steps] == ["prepare.expand", "again"]
    assert flat.steps[0].role is WorkflowRole.INPUT
    assert flat.steps[0].enclosing == ("prepare",)
    assert flat.steps[1].input_bindings == {"units": ("prepare.expand", "expanded")}
    assert flat.sub_workflows == {"prepare": _reference(21)}
    assert flatten_workflow(main, repository.read, maximum_depth=3) == flat


def test_flattening_refuses_a_tree_deeper_than_the_limit() -> None:
    repository = _Repository()
    _prepare, main = _pipeline(repository)

    with pytest.raises(DmwError) as refused:
        flatten_workflow(main, repository.read, maximum_depth=0)

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert "content.steps.0.workflow" in {
        problem.path
        for problem in definition_problems(
            repository.read(main),  # type: ignore[arg-type]
            "content",
            repository.context(depth=0),
        )
    }
