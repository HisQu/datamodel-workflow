"""Few-shot selector definition checks (vector-search.md V-7)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.prompts import PromptContent
from dmw.content.project.item_kinds import ProjectItemKind
from tests.content.process.item_checks import support

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.steps import StepContent


EXAMPLE: Final = support.reference(6)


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


def _examples_repository() -> support.Repository:
    repository = support.Repository()
    repository.items[EXAMPLE] = (ProjectItemKind.FEW_SHOT_EXAMPLE, None)
    repository.add(
        support.PROMPT,
        PromptContent(kind="prompt", name="Model", text="Model {document} like {examples}."),
    )
    return repository


def _examples_step(examples: JsonValue, inputs: JsonValue | None = None) -> StepContent:
    placeholders = support.agent_step()["placeholders"]
    assert isinstance(placeholders, dict)
    return support.step(
        support.agent_step(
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
    assert support.paths(_examples_step(ranked, takes_refs), repository) == set()
    assert path in support.paths(_examples_step(ranked), repository)
    takes_text: JsonValue = {"similar": {"accepts": ["text"], "required": False}}
    assert path in support.paths(_examples_step(ranked, takes_text), repository)


def test_pinned_few_shot_examples_must_be_few_shot_examples() -> None:
    repository = _examples_repository()
    assert (
        support.paths(
            _examples_step({"source": "items", "items": [{"version": str(EXAMPLE)}]}), repository
        )
        == set()
    )
    assert "content.definition.placeholders.examples.selector.examples.items.0" in support.paths(
        _examples_step({"source": "items", "items": [{"version": str(support.PROMPT)}]}), repository
    )
    assert (
        support.paths(_examples_step({"source": "tags", "tags": ["modelling"]}), repository)
        == set()
    )


def test_a_tool_input_takes_tagged_examples_as_text_units_but_no_ranking() -> None:
    tagged = support.step(
        support.tool_step(inputs={"units": _examples_selector({"source": "tags", "tags": ["x"]})})
    )
    assert support.paths(tagged) == set()
    ranked = support.step(
        support.tool_step(
            inputs={"units": _examples_selector({"source": "ranking", "input": "similar"})},
        )
    )
    assert "content.definition.inputs.units.selector.examples" in support.paths(ranked)
