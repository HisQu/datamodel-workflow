"""The step catalogue port (workflows.md W-12, processes.md P-3, P-6): what exists for
steps to name.

The DMW tools are the MCP endpoint's, the selector renderings, compaction methods and
built-in tools module C's. Module B never imports either; the composition injects a
catalogue, as it injects the check engine. B uses it to refuse definitions that name
something that does not exist, and lists it for the authoring forms (authoring-ui AU-9),
so no list is written twice (NFR-13).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.process.selectors import SelectorKind
    from dmw.content.process.tool_steps import BuiltinToolRef
    from dmw.content.process.tools import ToolInterface
    from dmw.content.process.value_kinds import ValueKind


class ToolResource(StrEnum):
    """What a DMW tool reads or writes, for the Workflow view's map of what reaches an
    agent's context (workflows.md, As built: resources and context)."""

    CORPUS = "corpus"
    MODEL = "model"
    """The ontology modules and competency questions of the content version."""
    REFERENCE_VOCABULARIES = "reference_vocabularies"
    THREAD_HISTORY = "thread_history"
    SKILLS = "skills"
    PROCESS_ITEMS = "process_items"
    CHANGE_SETS = "change_sets"
    STEP_OUTPUT = "step_output"


@dataclass(frozen=True, slots=True)
class CatalogueTool:
    """A DMW tool a step may list, the output part kind it submits, if any, what it reads
    or writes, and whether it writes."""

    name: str
    submits: ValueKind | None
    resource: ToolResource
    writes: bool = False


@dataclass(frozen=True, slots=True)
class CatalogueSelectorVersion:
    """A selector version's tool-input value kind and prompt-text eligibility (P-6)."""

    kind: SelectorKind
    version: int
    value_kind: ValueKind | None
    renders_text: bool


@dataclass(frozen=True, slots=True)
class CatalogueCompactionMethod:
    """A context compaction method (W-9) and the JSON Schema of its parameters."""

    method: str
    version: int
    description: str
    parameters_schema: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True)
class CatalogueBuiltinTool:
    """A built-in tool (P-3) with what it does and its interface."""

    reference: BuiltinToolRef
    description: str
    interface: ToolInterface


@dataclass(frozen=True, slots=True)
class StepCatalogueListing:
    """Everything the catalogue holds, each list in a fixed order."""

    dmw_tools: tuple[CatalogueTool, ...]
    selector_versions: tuple[CatalogueSelectorVersion, ...]
    compaction_methods: tuple[CatalogueCompactionMethod, ...]
    builtin_tools: tuple[CatalogueBuiltinTool, ...]


class StepCatalogue(Protocol):
    def tool(self, name: str) -> CatalogueTool | None:
        """The tool of this name, or `None` if there is none."""
        ...

    def selector_versions(self, kind: SelectorKind) -> frozenset[int]:
        """The versions of a selector kind that can be rendered; empty if none."""
        ...

    def selector_value_kind(self, kind: SelectorKind, version: int) -> ValueKind | None:
        """The value kind a selector version renders for a tool input (P-6); `None` if it
        renders only text."""
        ...

    def selector_renders_text(self, kind: SelectorKind, version: int) -> bool:
        """Whether this selector version renders text for an agent prompt placeholder."""
        ...

    def builtin_tool(self, reference: BuiltinToolRef) -> ToolInterface | None:
        """The interface of a built-in tool (P-3); `None` if there is no such tool."""
        ...

    def compaction_parameter_problems(
        self,
        method: str,
        version: int,
        parameters: Mapping[str, JsonValue],
        placeholder_names: frozenset[str],
    ) -> Sequence[str] | None:
        """`None` if the method and version do not exist; otherwise every problem with
        the parameters for a step with these placeholders (empty: they are valid)."""
        ...

    def listing(self) -> StepCatalogueListing:
        """Everything above, for forms that offer it (authoring-ui AU-3)."""
        ...
