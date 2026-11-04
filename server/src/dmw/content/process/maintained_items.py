"""Maintained items (ADR-0044): what a project may declare, the digest a maintained item is
built with, and the order rebuilds run in. Pure; the repository is read by
`services/process/maintained_items.py`.

A role in a project's bindings may be *maintained* by a tool step (`bindings.MaintainedItem`):
the bound item is what that step builds from what it reads. The item records the digest of
the declaration and of every item version the step read (`artifacts.BuiltRecord`), and it is
fresh where that digest equals the digest of what the step would read now. Freshness is
about inputs, as in Make or Bazel: nothing compares outputs, so neither the host's runtime
nor a tool's own nondeterminism makes an item stale.

Only steps whose output is a function of project content may be declared: a tool step whose
every input is a selector that needs no Run (no subject, no earlier output, no picked value,
no person). Anything else is flagged where it reads a changed item, never rebuilt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.process.selectors import (
    ItemValueSelector,
    LabelListSelector,
    OntologyTermFilter,
    OntologyTermsSelector,
)
from dmw.content.process.step_inputs import InputSource
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.value_kinds import ValueKind
from dmw.kernel.json_forms.rfc8785 import jcs_digest

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.bindings import MaintainedItem
    from dmw.content.process.selectors import Selector
    from dmw.content.process.steps import StepContent
    from dmw.content.process.tools import ToolContent
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import VersionRef

BUILD_DIGEST_FORMAT: Final = "dmw-build/1"


def rebuildable_selector(selector: Selector) -> bool:
    """Whether a selector reads project content only, the same at every Run of a version."""
    match selector:
        case LabelListSelector() | ItemValueSelector():
            return True
        case OntologyTermsSelector():
            return selector.filter is OntologyTermFilter.ALL
        case _:
            return False


def declaration_problems(
    declaration: MaintainedItem, step: StepContent, tool: ToolContent | None
) -> tuple[str, ...]:
    """Why `step` cannot keep an item up to date; empty if it can. `tool` is the item tool the
    step pins, or `None` for a built-in one."""
    definition = step.definition
    if not isinstance(definition, ToolStepDefinition):
        return ("it is not a tool step",)
    if tool is None:
        return ("it runs a built-in tool; only item tools rebuild maintained items",)
    problems: list[str] = []
    if definition.input_slots:
        problems.append("it takes inputs from earlier steps or people")
    for name, source in sorted(definition.inputs.items()):
        if isinstance(source, InputSource):
            problems.append(f"its input '{name}' comes from an earlier step")
        elif not rebuildable_selector(source.selector):
            problems.append(f"its input '{name}' depends on the Run ({source.selector.kind})")
    output = tool.outputs.get(declaration.output)
    if output is None:
        problems.append(f"its tool has no output '{declaration.output}'")
    elif output.kind is not ValueKind.ITEM:
        problems.append(f"its output '{declaration.output}' is no item")
    unknown = sorted(set(declaration.parameters) - set(tool.parameters))
    if unknown:
        problems.append(f"its tool takes no parameter {', '.join(unknown)}")
    return tuple(problems)


def build_digest(declaration: MaintainedItem, reads: Iterable[tuple[str, VersionRef]]) -> str:
    """The digest a maintained item is built with: its declaration, and every item version
    its step read, by the input that read it, in input order. Equal digests mean equal
    inputs: the same versions read by other inputs are other inputs."""
    read: list[JsonValue] = [[name, str(reference)] for name, reference in reads]
    return jcs_digest(
        {
            "format": BUILD_DIGEST_FORMAT,
            "step": declaration.step,
            "output": declaration.output,
            "parameters": declaration.parameters,
            "reads": read,
        }
    )


def build_dependencies(
    definition: ToolStepDefinition, reads: Iterable[tuple[str, VersionRef]]
) -> frozenset[ItemId]:
    """The items whose change moves a maintained item's build: every item its step reads,
    but through a version the step pins. A pinned read stays the same whatever its item
    holds now, so a step may read an earlier version of its own item without a cycle."""
    pinned: set[tuple[str, VersionRef]] = set()
    for name, source in definition.inputs.items():
        if isinstance(source, InputSource):
            continue
        match source.selector:
            case (
                LabelListSelector(label_list=PinnedItemSelector() as named)
                | ItemValueSelector(item=PinnedItemSelector() as named)
                | OntologyTermsSelector(annotation_properties_from=PinnedItemSelector() as named)
            ):
                pinned.add((name, named.reference))
            case _:
                pass
    return frozenset(
        reference.item_id for name, reference in reads if (name, reference) not in pinned
    )


@dataclass(frozen=True, slots=True)
class BuildCycle:
    """Maintained items that read each other, directly or through others."""

    items: frozenset[ItemId]


def rebuild_levels(
    reads: Mapping[ItemId, frozenset[ItemId]],
) -> tuple[tuple[ItemId, ...], ...] | BuildCycle:
    """The maintained items (`reads`' keys, with their `build_dependencies`) in levels: an
    item comes after every maintained item it depends on. A cycle, a self-read included, is
    `BuildCycle`."""
    remaining = {item: read & reads.keys() for item, read in reads.items()}
    levels: list[tuple[ItemId, ...]] = []
    while remaining:
        ready = sorted((item for item, read in remaining.items() if not read), key=str)
        if not ready:
            return BuildCycle(frozenset(remaining))
        levels.append(tuple(ready))
        for item in ready:
            del remaining[item]
        for item, read in remaining.items():
            remaining[item] = read - frozenset(ready)
    return tuple(levels)
