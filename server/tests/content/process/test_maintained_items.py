"""Spec: ADR-0044, maintained items. A project declares which item a tool step keeps up to
date; only steps whose output is a function of project content may be declared; the item is
fresh where its build digest, over the declaration and every item version read, is the one
its step would read now; rebuilds run in the order of their reads, and a cycle is refused."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.artifacts import (
    ArtifactContent,
    BuiltRecord,
    parse_artifact,
    serialise_artifact,
)
from dmw.content.process.bindings import MaintainedItem, ProjectBindings
from dmw.content.process.maintained_items import (
    BuildCycle,
    build_dependencies,
    build_digest,
    declaration_problems,
    rebuild_levels,
)
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.public.project import read_item_file
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

ITEMS: Final = Path(__file__).parents[3] / "seed/library/items"
RENDER_STEP: Final = "01a15806-d722-75c5-a78e-28b6426228b0@e654afcbc11bb530dfd53b581b17d3f74c8db0c4"
GUIDELINE: Final = "01a15806-d722-75c5-a78e-28c778ca98ac"
LABELS: Final = VersionRef.parse("01a15806-d722-75c5-a78e-28c64e2dc86f@" + "1" * 40)
MODULE: Final = VersionRef.parse("01a15b45-dd91-7656-b182-e982153b13b2@" + "2" * 40)


def _render_step() -> StepContent:
    content = read_item_file((ITEMS / "steps/render-the-annotation-guideline.json").read_bytes())
    assert isinstance(content.content, StepContent)
    return content.content


def _render_tool() -> ToolContent:
    content = read_item_file((ITEMS / "tools/render-annotation-guideline.mjs").read_bytes())
    assert isinstance(content.content, ToolContent)
    return content.content


def _declared(**changes: JsonValue) -> MaintainedItem:
    return MaintainedItem.model_validate(
        {"step": RENDER_STEP, "output": "guideline", "parameters": {"language": "de"}, **changes}
    )


def test_the_library_guideline_render_step_may_keep_an_item_up_to_date() -> None:
    assert declaration_problems(_declared(), _render_step(), _render_tool()) == ()


def test_a_step_that_depends_on_the_run_cannot_keep_an_item_up_to_date() -> None:
    fields = json.loads((ITEMS / "steps/render-the-annotation-guideline.json").read_bytes())
    fields["inputs"]["terms"]["selector"]["filter"] = "labels_matching_subject"
    on_subject = read_item_file(readable_json_bytes(fields)).content
    assert isinstance(on_subject, StepContent)
    problems = declaration_problems(_declared(), on_subject, _render_tool())
    assert any("'terms' depends on the Run" in problem for problem in problems)


def test_an_unknown_output_or_parameter_is_refused_and_named() -> None:
    problems = declaration_problems(
        _declared(output="report", parameters={"colour": "red"}), _render_step(), _render_tool()
    )
    assert any("no output 'report'" in problem for problem in problems)
    assert any("no parameter colour" in problem for problem in problems)


def test_a_built_in_tool_cannot_keep_an_item_up_to_date() -> None:
    problems = declaration_problems(_declared(), _render_step(), None)
    assert problems == ("it runs a built-in tool; only item tools rebuild maintained items",)


READS: Final = [("label_list", LABELS), ("terms", MODULE)]


def test_the_build_digest_is_the_same_for_the_same_reads() -> None:
    assert build_digest(_declared(), list(READS)) == build_digest(_declared(), list(READS))


@pytest.mark.parametrize(
    ("changed", "reads"),
    [
        ({}, [("label_list", LABELS)]),
        ({}, [*READS, ("terms", VersionRef.parse(f"{GUIDELINE}@{'3' * 40}"))]),
        ({}, [("label_list", MODULE), ("terms", LABELS)]),
        ({"parameters": {"language": "en"}}, READS),
        ({"output": "other"}, READS),
    ],
    ids=[
        "a source removed",
        "a module added",
        "the same versions read by other inputs",
        "another parameter",
        "another output",
    ],
)
def test_the_build_digest_changes_with_any_input_or_the_declaration(
    changed: dict[str, JsonValue], reads: list[tuple[str, VersionRef]]
) -> None:
    assert build_digest(_declared(**changed), reads) != build_digest(_declared(), READS)


def test_rebuilds_run_after_every_maintained_item_they_read() -> None:
    first, second, third = ItemId.generate(), ItemId.generate(), ItemId.generate()
    other = ItemId.generate()
    levels = rebuild_levels(
        {third: frozenset({second, other}), second: frozenset({first}), first: frozenset({other})}
    )
    assert levels == ((first,), (second,), (third,))


@pytest.mark.parametrize("pinned", [True, False], ids=["a pinned version", "as it is now"])
def test_a_step_may_read_an_earlier_version_of_its_own_item_it_pins(*, pinned: bool) -> None:
    """Sol round 1, S3: a pinned read stays the same whatever its item holds now, so it
    orders no rebuild; reading the item as it is now is a cycle."""
    guideline = VersionRef.parse(f"{GUIDELINE}@{'4' * 40}")
    fields = json.loads((ITEMS / "steps/render-the-annotation-guideline.json").read_bytes())
    fields["inputs"]["previous"] = {
        "source": "selector",
        "selector": {
            "kind": "item",
            "version": 1,
            "item": {"version": str(guideline)} if pinned else {"item": GUIDELINE},
        },
    }
    step = read_item_file(readable_json_bytes(fields)).content
    assert isinstance(step, StepContent)
    assert isinstance(step.definition, ToolStepDefinition)
    reads = [*READS, ("previous", guideline)]

    depends_on = build_dependencies(step.definition, reads)

    assert (guideline.item_id in depends_on) is not pinned
    levels = rebuild_levels({guideline.item_id: depends_on})
    assert isinstance(levels, BuildCycle) is not pinned


@pytest.mark.parametrize("self_read", [True, False], ids=["reads itself", "two read each other"])
def test_maintained_items_that_read_each_other_are_a_cycle(*, self_read: bool) -> None:
    first, second = ItemId.generate(), ItemId.generate()
    reads = (
        {first: frozenset({first})}
        if self_read
        else {first: frozenset({second}), second: frozenset({first})}
    )
    cycle = rebuild_levels(reads)
    assert isinstance(cycle, BuildCycle)
    assert cycle.items == frozenset(reads)


def test_a_maintained_role_must_be_bound_and_name_its_own_item() -> None:
    declared = {"step": RENDER_STEP, "output": "guideline"}
    with pytest.raises(ValidationError, match="must be bound: guideline"):
        ProjectBindings.model_validate({"roles": {}, "maintained": {"guideline": declared}})
    with pytest.raises(ValidationError, match="two maintained roles name the same item"):
        ProjectBindings.model_validate(
            {
                "roles": {"guideline": GUIDELINE, "guideline_en": GUIDELINE},
                "maintained": {"guideline": declared, "guideline_en": declared},
            }
        )
    bindings = ProjectBindings.model_validate(
        {"roles": {"guideline": GUIDELINE}, "maintained": {"guideline": declared}}
    )
    assert bindings.maintained_targets() == {ItemId.parse(GUIDELINE): "guideline"}


@pytest.mark.parametrize("media_type", ["text/markdown", "application/json"])
def test_the_built_record_reads_back_as_written(media_type: str) -> None:
    built = BuiltRecord(step=RENDER_STEP, digest=build_digest(_declared(), READS))
    artifact = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Annotation guideline",
            "media_type": media_type,
            "schema": "markdown" if media_type == "text/markdown" else "x/1",
            "derived_from": [str(LABELS)],
            "content": "# Guideline" if media_type == "text/markdown" else {"k": 1},
            "built": built.model_dump(),
        }
    )
    assert parse_artifact(serialise_artifact(ItemId.generate(), artifact)).content.built == built


@pytest.mark.parametrize(
    "path",
    [
        "../../rg/rg-derived/items/artifacts/annotation-guideline.md",
        "artifacts/library-bindings.json",
    ],
)
def test_an_artifact_without_a_built_record_keeps_its_bytes(path: str) -> None:
    original = (ITEMS / path).read_bytes()
    stored = parse_artifact(original)
    assert serialise_artifact(stored.item_id, stored.content) == original
