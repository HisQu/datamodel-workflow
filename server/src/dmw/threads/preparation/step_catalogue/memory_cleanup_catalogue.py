"""The built-in tools of the `memory-cleanup` Workflow (memory.md MEM-6, processes.md P-3).

One tool per stateless cleanup operation of `MemoryCleanup`. Each takes its period as a
parameter, so the Workflow's tool steps decide the rules, and reports what it did as a text
output. They run on the server, in the project of the Thread the Workflow runs in. Built
provisionally, awaiting acceptance: who may start such a Workflow is the library's choice.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter

from dmw.content.public.process import (
    BuiltinToolRef,
    ModelUse,
    ToolInterface,
    ToolParameter,
    ValueKind,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

REPORT_OUTPUT: Final = "report"
"""The one output of each cleanup tool: a sentence saying how many memories moved."""

MAXIMUM_PERIOD_DAYS: Final = 3650

_PARAMETER: Final = TypeAdapter(ToolParameter)


@dataclass(frozen=True, slots=True)
class CleanupTool:
    """One cleanup operation as a built-in tool."""

    reference: BuiltinToolRef
    parameter: str
    """The period it takes, in days."""
    default_days: int
    """MEM-9's default for the period."""
    period_description: str
    description: str


FLAG_UNUSED_MEMORIES: Final = CleanupTool(
    reference=BuiltinToolRef(name="flag_unused_memories", version=1),
    parameter="stale_after_days",
    default_days=90,
    period_description="Days an active memory goes unused (counted from creation if never used).",
    description="Flag active memories unused for the period as stale, for owners to act on.",
)
RETIRE_STALE_MEMORIES: Final = CleanupTool(
    reference=BuiltinToolRef(name="retire_stale_memories", version=1),
    parameter="grace_days",
    default_days=30,
    period_description="Days a memory may stay stale before it is retired.",
    description="Retire memories that stayed stale longer than the grace period.",
)
EXPIRE_MEMORY_PROPOSALS: Final = CleanupTool(
    reference=BuiltinToolRef(name="expire_memory_proposals", version=1),
    parameter="proposal_expiry_days",
    default_days=14,
    period_description="Days a proposed memory may wait for an answer.",
    description="Discard proposed memories nobody confirmed within the period.",
)
PURGE_MEMORIES: Final = CleanupTool(
    reference=BuiltinToolRef(name="purge_memories", version=1),
    parameter="retention_days",
    default_days=30,
    period_description="Days a retired or discarded memory is kept before it is deleted.",
    description="Delete retired and discarded memories past their retention, leaving no record.",
)

CLEANUP_TOOLS: Final[Mapping[BuiltinToolRef, CleanupTool]] = MappingProxyType(
    {
        tool.reference: tool
        for tool in (
            FLAG_UNUSED_MEMORIES,
            RETIRE_STALE_MEMORIES,
            EXPIRE_MEMORY_PROPOSALS,
            PURGE_MEMORIES,
        )
    }
)
"""In the order of the Workflow's steps (MEM-6 steps 1, 3, 4, 5)."""


def cleanup_interface(tool: CleanupTool) -> ToolInterface:
    return ToolInterface(
        inputs=MappingProxyType({}),
        parameters=MappingProxyType(
            {
                tool.parameter: _PARAMETER.validate_python(
                    {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": MAXIMUM_PERIOD_DAYS,
                        "default": tool.default_days,
                        "description": tool.period_description,
                    }
                )
            }
        ),
        outputs=MappingProxyType({REPORT_OUTPUT: ValueKind.TEXT}),
        model_use=ModelUse.NONE,
        limits=None,
    )
