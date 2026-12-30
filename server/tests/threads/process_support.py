"""Fictional process items for tool-turn tests: an item tool, steps that run it, the
built-in check step, a skill and Workflows; and merging them as reviewed content."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import SkillContent, StepContent, WorkflowContent
from dmw.content.public.project import CreateItem, ReplaceItem
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from tests.content.process.test_process_item_formats import TOOL_FILE, embedding_tool_file
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.project import ChangeSetView, ItemContent, ItemEdit
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef
    from tests.threads.support import World

TOOL_RUNS: Final = TOOL_RUNS_V2_FEATURE
"""The feature a fake connector lists to get tool runs (`tests/threads/tool_run_support.py`)."""


def _guideline_tool_file() -> bytes:
    text = TOOL_FILE.replace('name = "expand_abbreviations"', 'name = "render_guideline"')
    text = text.replace(
        '// [outputs.expanded]\n// kind = "text_units"', '// [outputs.guideline]\n// kind = "item"'
    )
    return text.encode()


RECORDS: Final[JsonValue] = {
    "kind": "derived_records",
    "version": 1,
    "record_kind": "corpus-vectors/1",
    "documents_of": "candidates",
}
"""The records selector of a step whose input `candidates` names the examples it ranks."""
RANK_TOOL: Final = TOOL_FILE.replace(
    '[inputs.units]\n// accepts = ["text_units"]\n// required = true',
    '[inputs.candidates]\n// accepts = ["item_refs", "text_units"]\n// required = false\n//\n'
    '// [inputs.records]\n// accepts = ["text_units"]\n// required = true',
)
"""A tool file that ranks `candidates` by their `records`."""


def subject_input() -> JsonValue:
    return {
        "units": {
            "source": "selector",
            "selector": {
                "kind": "subject_text",
                "version": 1,
                "scope": "document",
                "render": "plain",
            },
        }
    }


def tool_step(tool: str, **changes: JsonValue) -> StepContent:
    definition: dict[str, JsonValue] = {
        "kind": "tool",
        "name": "Run a fictional tool",
        "description": "",
        "tool": tool,
        "inputs": subject_input(),
        "input_slots": {},
        "parameters": {},
        "propose": None,
        "requirements": [],
        "limits": None,
        **changes,
    }
    return StepContent.model_validate({"kind": "step", "definition": definition})


def check_step() -> StepContent:
    return tool_step(
        "builtin:run_checks@1",
        name="Run the checks",
        inputs={"change_set": {"source": "input", "input": "change_set"}},
        input_slots={"change_set": {"accepts": ["change_set"], "required": True}},
    )


def merge_step() -> StepContent:
    return tool_step(
        "builtin:merge_change_set@1",
        name="Merge the change set",
        inputs={"change_set": {"source": "input", "input": "change_set"}},
        input_slots={"change_set": {"accepts": ["change_set"], "required": True}},
    )


def change_set_review_step() -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the change set",
                "description": "",
                "instructions": "Review the fictional change set.",
                "inputs": {"change_set": {"accepts": ["change_set"], "required": True}},
                "response": {"kind": "review_change_set", "input": "change_set"},
            },
        }
    )


def workflow(steps: list[JsonValue]) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Fictional tool pipeline",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": steps,
            "exports": {},
            "derived_from": None,
        }
    )


def use(
    key: str, step: str, bindings: JsonValue | None = None, *, start: str = "automatic"
) -> JsonValue:
    return {
        "key": key,
        "step": step,
        "role": "main",
        "start": start,
        "input_bindings": bindings or {},
    }


@dataclass
class Proposal:
    """A change set opened by a test, item by item, each pinning the ones before."""

    world: World
    view: ChangeSetView | None = None
    seen: set[str] = field(default_factory=set)

    async def add(self, content: ItemContent) -> str:
        return await self._commit(CreateItem(content), content)

    async def replace(self, item_id: ItemId, content: ItemContent) -> str:
        """A new version of an item of the merged content."""
        return await self._commit(ReplaceItem(item_id, content), content)

    async def _commit(self, edit: ItemEdit, content: ItemContent) -> str:
        changes = self.world.content.project_change_sets
        if self.view is None:
            self.view = await changes.propose_change_set(
                project_id=self.world.project_id,
                title="Fictional process items",
                edits=[edit],
                actor=self.world.host,
                admit_pins=admit_any_pins,
            )
        else:
            self.view = await changes.commit_item_edits(
                self.view.record.change_set_id,
                expected_head=self.view.diff.head,
                edits=[edit],
                actor=self.world.host,
                admit_pins=admit_any_pins,
            )
        (reference,) = (
            item.new
            for item in self.view.diff.items
            if item.kind is content.item_kind and str(item.new) not in self.seen
        )
        assert reference is not None
        self.seen.add(str(reference))
        return str(reference)

    async def merge(self) -> CollectionVersionRef:
        """Merge as reviewed content; the new model version."""
        assert self.view is not None
        await self.world.content.change_sets.merge_change_set(
            self.view.record.change_set_id,
            reviewed_head=self.view.diff.head,
            actor=self.world.host,
            reason="Reviewed fictional process items.",
        )
        return await self.world.content.project_content.latest_version(self.world.project_id)


def expand_tool() -> ItemContent:
    return parse_tool(TOOL_FILE.encode()).content


def embedding_tool(location: str = "local") -> ItemContent:
    """An embedding tool with a fictional model at `location` (`local` or `api`)."""
    return parse_tool(embedding_tool_file(location).encode()).content


def guideline_tool() -> ItemContent:
    return parse_tool(_guideline_tool_file()).content


def lookup_skill() -> SkillContent:
    return SkillContent(
        kind="skill",
        name="ontology-lookup",
        description="Find ontology terms step by step.",
        files=(),
        body="# Ontology lookup\n\nSearch terms, then read their cards.\n",
    )


async def merge_after_review(proposal: Proposal) -> list[JsonValue]:
    """A merge step after the change set review keyed `review`, added to `proposal`."""
    merge = await proposal.add(merge_step())
    return [use("merge", merge, {"change_set": {"from_step": "review", "part": "result"}})]
