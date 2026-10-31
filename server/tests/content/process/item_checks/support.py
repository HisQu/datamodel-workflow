"""Shared fictional definitions and repository for process-item check families."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_rules import (
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skills import SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import parse_tool
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.content.process.test_process_item_formats import TOOL_FILE

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.definition_files import ProcessContent


def reference(number: int) -> VersionRef:
    return VersionRef(
        item_id=ItemId.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8{number:03x}"),
        version=GitObjectId(f"{number:040x}"),
    )


TOOL: Final = reference(1)
PROMPT: Final = reference(2)
SKILL: Final = reference(3)
ARTIFACT_ITEM: Final = reference(4).item_id
LABEL_LIST: Final = reference(5)


class Repository:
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


def tool_step(**changes: JsonValue) -> dict[str, JsonValue]:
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


def step(definition: dict[str, JsonValue]) -> StepContent:
    return StepContent.model_validate({"kind": "step", "definition": definition})


def paths(content: ProcessContent, repository: Repository | None = None) -> set[str]:
    context = (repository or Repository()).context()
    return {problem.path for problem in definition_problems(content, "content", context)}


def agent_step(**changes: JsonValue) -> dict[str, JsonValue]:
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


def workflow(steps: list[JsonValue], exports: JsonValue | None = None) -> WorkflowContent:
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


def pipeline(repository: Repository) -> tuple[VersionRef, VersionRef]:
    """`prepare` (expand, exports `expanded`) and `main`, which uses it as an input and
    feeds the export into a tool step with a slot."""
    expand = repository.add(reference(20), step(tool_step()))
    prepare = repository.add(
        reference(21),
        workflow(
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
        reference(22),
        step(
            tool_step(
                inputs={"units": {"source": "input", "input": "units"}},
                input_slots={"units": {"accepts": ["text_units"], "required": True}},
            )
        ),
    )
    main = repository.add(
        reference(23),
        workflow(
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
