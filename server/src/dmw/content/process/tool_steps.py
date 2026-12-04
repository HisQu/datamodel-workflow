"""Tool steps: one pinned tool version run on frozen inputs, with no agent and no prompt
(processes.md P-1, P-3, P-7).

The tool is an item tool (`VersionRef`, run on the host's connector) or a built-in tool
(`builtin:<name>@<version>`, run on the server). Each tool input is filled from a selector
rendered as a value, or from an input slot the Workflow wires. A step may `propose` one
output: as an item edit in a change set of project content, or, for a `corpus_import`, as
an import into the Thread's corpus in a change set of that corpus (Q-30). The server opens
the change set when the run completes.

A tool step's output parts are its tool's outputs, by name, plus `result` (the change set)
when it proposes. They need the pinned tool, so they are computed in
`definition_checks.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self, override

from pydantic import (
    ConfigDict,
    Discriminator,
    Field,
    JsonValue,
    StringConstraints,
    Tag,
    model_validator,
)

from dmw.content.corpus.import_input import ImportMode
from dmw.content.process.declarations.model import DeclaredInputs, DeclaredOutputs
from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    ItemSelector,
    KeyName,
    VersionRefText,
)
from dmw.content.process.lifecycle import OptionalLifecycle
from dmw.content.process.requirements import CapabilityRequirement
from dmw.content.process.selectors import DerivedRecordsSelector
from dmw.content.process.step_inputs import (
    InputSlot,
    InputSource,
    PlaceholderSource,
    SelectorSource,
)
from dmw.content.process.translations import Translations
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.vocabulary_types import KindOf, ProjectTypes, StepDerivation
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

MAXIMUM_TOOL_INPUTS: Final = 20
PROPOSED_CHANGE_SET_PART: Final = "result"
"""The part that holds the change set a proposing tool step opened."""
_BUILTIN_PREFIX: Final = "builtin:"
_BUILTIN_TOOL_PATTERN: Final = r"^builtin:([a-z][a-z0-9_]{0,62})@([1-9][0-9]{0,5})$"

BuiltinToolText = Annotated[str, StringConstraints(pattern=_BUILTIN_TOOL_PATTERN)]
"""`builtin:<name>@<version>`: a tool that ships with DMW and runs on the server."""


@dataclass(frozen=True, slots=True)
class BuiltinToolRef:
    name: str
    version: int

    @classmethod
    def parse(cls, text: str) -> BuiltinToolRef:
        match = re.fullmatch(_BUILTIN_TOOL_PATTERN, text)
        if match is None:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "A built-in tool is named 'builtin:<name>@<version>'.",
            )
        return cls(name=match.group(1), version=int(match.group(2)))

    @override
    def __str__(self) -> str:
        return f"{_BUILTIN_PREFIX}{self.name}@{self.version}"


type ToolReference = VersionRef | BuiltinToolRef


def parse_tool_reference(text: str) -> ToolReference:
    if text.startswith(_BUILTIN_PREFIX):
        return BuiltinToolRef.parse(text)
    return VersionRef.parse(text)


class ProposalTarget(DefinitionModel):
    """An item of project content: a new one, or a new version of a named one."""

    kind: ProjectItemKind
    item: ItemSelector | Literal["new"]
    """A new item, or one named like any item (W-4)."""
    name: ItemName


CORPUS_TARGET_KIND: Final = "corpus"


class CorpusProposalTarget(DefinitionModel):
    """The corpus the Thread is bound to: the output's documents are imported in a change
    set of that corpus, which a curator merges (Q-30)."""

    kind: Literal["corpus"]
    corpus: Literal["bound"]
    """The Thread's corpus binding; a Thread without one cannot run the step."""
    mode: ImportMode
    """`upsert` keeps documents the import does not name; `replace_all` removes them."""


def _target_variant(target: object) -> str:
    kind = target.get("kind") if isinstance(target, dict) else getattr(target, "kind", None)
    return CORPUS_TARGET_KIND if kind == CORPUS_TARGET_KIND else "item"


type AnyProposalTarget = Annotated[
    Annotated[ProposalTarget, Tag("item")] | Annotated[CorpusProposalTarget, Tag("corpus")],
    Discriminator(_target_variant),
]


class ProposeOutput(DefinitionModel):
    """Propose output `output` in a change set when the run completes."""

    model_config = ConfigDict(populate_by_name=True)

    output: KeyName
    target: AnyProposalTarget = Field(alias="as")
    title: ItemName
    """The change set's title."""


PositiveLimit = Annotated[int, Field(ge=1)]


class ToolStepLimits(DefinitionModel):
    """Overrides below the tool's own limits; `None` keeps the tool's."""

    timeout_seconds: PositiveLimit | None
    memory_megabytes: PositiveLimit | None
    output_megabytes: PositiveLimit | None


class ToolStepDefinition(DefinitionModel):
    kind: Literal["tool"]
    name: ItemName
    description: DefinitionText
    translations: Translations = None
    tool: VersionRefText | BuiltinToolText
    """The tool version, pinned (W-5), or a built-in tool."""
    inputs: dict[KeyName, PlaceholderSource] = Field(max_length=MAXIMUM_TOOL_INPUTS)
    """Tool input name → its source: exactly the tool's inputs."""
    input_slots: dict[KeyName, InputSlot] = Field(max_length=MAXIMUM_TOOL_INPUTS)
    """Slots the Workflow wires from earlier steps' parts."""
    parameters: dict[KeyName, JsonValue]
    """Values for the tool's declared parameters; omitted ones take the declared default."""
    propose: ProposeOutput | None
    requirements: tuple[CapabilityRequirement, ...]
    """Used when the tool calls a model (capabilities.md)."""
    limits: ToolStepLimits | None
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    types: ProjectTypes = None
    """Classes of the project's vocabulary this step is (processes.md P-18)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (P-19); `None` for none."""
    derived_from: StepDerivation = None
    """The exact step versions this one was derived from (P-16); `None` for none."""
    declared_inputs: DeclaredInputs = None
    """What the step takes (ADR-0032 D2); `None` derives it on read."""
    declared_outputs: DeclaredOutputs = None
    """What the step gives (ADR-0032 D2); `None` derives it on read."""

    @model_validator(mode="after")
    def _inputs_read_declared_slots(self) -> Self:
        for name, source in self.inputs.items():
            if isinstance(source, InputSource) and source.input not in self.input_slots:
                message = f"tool input '{name}' reads slot '{source.input}', which is not declared"
                raise ValueError(message)
            if isinstance(source, SelectorSource) and isinstance(
                source.selector, DerivedRecordsSelector
            ):
                named = self.inputs.get(source.selector.documents_of)
                if (
                    named is None
                    or source.selector.documents_of == name
                    or (
                        isinstance(named, SelectorSource)
                        and isinstance(named.selector, DerivedRecordsSelector)
                    )
                ):
                    message = (
                        f"tool input '{name}' reads the documents of input "
                        f"'{source.selector.documents_of}', which must be another input of "
                        "the step that names items"
                    )
                    raise ValueError(message)
        return self

    @property
    def tool_reference(self) -> ToolReference:
        return parse_tool_reference(self.tool)

    def slots(self) -> Mapping[str, InputSlot]:
        return MappingProxyType(self.input_slots)

    def output_part_kinds_for(
        self, tool_outputs: Mapping[str, ValueKind]
    ) -> Mapping[str, frozenset[ValueKind]]:
        """The step's parts, given its tool's declared outputs."""
        parts = {name: frozenset({kind}) for name, kind in tool_outputs.items()}
        if self.propose is not None:
            parts[PROPOSED_CHANGE_SET_PART] = frozenset({ValueKind.CHANGE_SET})
        return MappingProxyType(parts)
