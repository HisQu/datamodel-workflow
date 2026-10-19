"""The step catalogue port (workflows.md W-12, processes.md P-3, P-6): what exists for
steps to name.

The DMW tools are the MCP endpoint's, the selector renderings, compaction methods and
built-in tools module C's. Module B never imports either; the composition injects a
catalogue, as it injects the check engine. B uses it only to refuse definitions that name
something that does not exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.process.selectors import SelectorKind
    from dmw.content.process.tool_steps import BuiltinToolRef
    from dmw.content.process.tools import ToolInterface
    from dmw.content.process.values import ValueKind


@dataclass(frozen=True, slots=True)
class CatalogueTool:
    """A DMW tool a step may list, and the output part kind it submits, if any."""

    name: str
    submits: ValueKind | None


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
