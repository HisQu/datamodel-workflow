"""The payloads one `turn.start` and one `turn.finished` may carry: an agent turn, a tool turn of
`tool_runs/1`, or a tool run of `tool_runs/2`. Each variant is told apart by a field only it
requires: `run` and `run_report` for a tool run, `tool` and `tool_run` for a tool turn."""

from __future__ import annotations

from typing import Annotated, Final

from pydantic import Discriminator, Tag

from dmw.threads.protocol.tool_runs import ToolRunFinished, ToolRunStart
from dmw.threads.protocol.tool_turns import ToolTurnFinished, ToolTurnStart
from dmw.threads.protocol.turns import TurnFinished, TurnStart

_AGENT: Final = "agent"
_TOOL: Final = "tool"
_RUN: Final = "run"


def _turn_start_variant(payload: object) -> str:
    if isinstance(payload, dict):
        return _RUN if "run" in payload else _TOOL if "tool" in payload else _AGENT
    if isinstance(payload, ToolRunStart):
        return _RUN
    return _TOOL if isinstance(payload, ToolTurnStart) else _AGENT


def _turn_finished_variant(payload: object) -> str:
    if isinstance(payload, dict):
        return _RUN if "run_report" in payload else _TOOL if "tool_run" in payload else _AGENT
    if isinstance(payload, ToolRunFinished):
        return _RUN
    return _TOOL if isinstance(payload, ToolTurnFinished) else _AGENT


TurnStartPayload = Annotated[
    Annotated[TurnStart, Tag(_AGENT)]
    | Annotated[ToolTurnStart, Tag(_TOOL)]
    | Annotated[ToolRunStart, Tag(_RUN)],
    Discriminator(_turn_start_variant),
]
"""An agent turn, a tool turn (feature `tool_runs/1`) or a tool run (feature `tool_runs/2`)."""

TurnFinishedPayload = Annotated[
    Annotated[TurnFinished, Tag(_AGENT)]
    | Annotated[ToolTurnFinished, Tag(_TOOL)]
    | Annotated[ToolRunFinished, Tag(_RUN)],
    Discriminator(_turn_finished_variant),
]
"""The result of an agent turn, a tool turn (`tool_runs/1`) or a tool run (`tool_runs/2`)."""
