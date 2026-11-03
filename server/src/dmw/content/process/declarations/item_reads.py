"""The parts an agent step's prompt reads from one project item, as step inputs (Q1 option A,
Johannes, 3 Nov; ADR-0032 amendment 2, accepted 3 Nov): a placeholder whose selector reads one item
(an `item` selector, or a `label_list` one) takes that item as an optional input. Its default is
what the selector names, by the project's role (PG-5), as an item or pinned, so the step reads
its own item until a Run gives another version; preparation then reads that version through the
same selector. Derived on read: no stored step changes. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_model import item_class
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.definition_values import KEY_NAME_LENGTH, PinnedItemSelector
from dmw.content.process.selectors import ItemValueSelector, LabelListSelector
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import AgentStepDefinition
from dmw.content.process.value_kinds import ValueKind
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping, Set

    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.steps import StepDefinition
    from dmw.kernel.refs import VersionRef

_SUFFIX: Final = "_item"


@dataclass(frozen=True, slots=True)
class ItemRead:
    """One placeholder that reads one project item, and how."""

    placeholder: str
    selector: ItemValueSelector | LabelListSelector

    @property
    def target(self) -> ItemSelector:
        """What the step names: a role, an item or a pinned version."""
        if isinstance(self.selector, LabelListSelector):
            return self.selector.label_list
        return self.selector.item

    def declaration(self, name: str) -> InputDeclaration:
        """The step input a Run fills to read another version: optional, its default the
        step's own target."""
        accepts = (
            TypeRef(type=item_class(ProjectItemKind.LABEL_LIST))
            if isinstance(self.selector, LabelListSelector)
            else TypeRef.of_stored(ValueKind.ITEM)
        )
        return InputDeclaration(
            name=name,
            accepts=(accepts,),
            required=False,
            default=self.target.model_dump(mode="json"),
            label=name.replace("_", " ").capitalize(),
            description="What the prompt reads here: the project's, unless this Run gives another.",
        )

    def reading(self, version: VersionRef) -> ItemValueSelector | LabelListSelector:
        """The same selector, reading `version` instead of its own target."""
        pinned = PinnedItemSelector(version=str(version))
        if isinstance(self.selector, LabelListSelector):
            return self.selector.model_copy(update={"label_list": pinned})
        return self.selector.model_copy(update={"item": pinned})


def item_reads(definition: StepDefinition, taken: Set[str]) -> Mapping[str, ItemRead]:
    """Each placeholder of an agent step that reads one project item, by the input it takes:
    the placeholder's name, or `<name>_item` where a slot or binding input has the name."""
    if not isinstance(definition, AgentStepDefinition):
        return {}
    reads: dict[str, ItemRead] = {}
    for placeholder, source in definition.placeholders.items():
        if isinstance(source, SelectorSource) and isinstance(
            source.selector, ItemValueSelector | LabelListSelector
        ):
            name = _free(placeholder, {*taken, *reads})
            reads[name] = ItemRead(placeholder=placeholder, selector=source.selector)
    return reads


def _free(name: str, taken: Set[str]) -> str:
    """`name`, else the first free one of `name_item`, `name_item_2`, …, its stem shortened so
    each stays a key name."""
    candidate, number = name, 1
    while candidate in taken:
        suffix = _SUFFIX if number == 1 else f"{_SUFFIX}_{number}"
        candidate = f"{name[: KEY_NAME_LENGTH - len(suffix)]}{suffix}"
        number += 1
    return candidate
