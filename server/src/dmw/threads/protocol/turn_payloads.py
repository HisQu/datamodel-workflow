"""The payloads one `turn.start` and one `turn.finished` may carry: an agent turn, or a tool run
of `tool_runs/2`. A tool run is told apart by a field only it requires: `run` and `run_report`.
`tool_runs/1`'s tool turns are retired (decision O-1, 3 Nov): this server neither sends nor
reads them."""

from __future__ import annotations

from typing import Annotated, Final

from pydantic import Discriminator, Tag

from dmw.threads.protocol.tool_runs import ToolRunFinished, ToolRunStart
from dmw.threads.protocol.turns import TurnFinished, TurnStart

_AGENT: Final = "agent"
_RUN: Final = "run"


def _turn_start_variant(payload: object) -> str:
    if isinstance(payload, dict):
        return _RUN if "run" in payload else _AGENT
    return _RUN if isinstance(payload, ToolRunStart) else _AGENT


def _turn_finished_variant(payload: object) -> str:
    if isinstance(payload, dict):
        return _RUN if "run_report" in payload else _AGENT
    return _RUN if isinstance(payload, ToolRunFinished) else _AGENT


TurnStartPayload = Annotated[
    Annotated[TurnStart, Tag(_AGENT)] | Annotated[ToolRunStart, Tag(_RUN)],
    Discriminator(_turn_start_variant),
]
"""An agent turn or a tool run (feature `tool_runs/2`)."""

TurnFinishedPayload = Annotated[
    Annotated[TurnFinished, Tag(_AGENT)] | Annotated[ToolRunFinished, Tag(_RUN)],
    Discriminator(_turn_finished_variant),
]
"""The result of an agent turn or a tool run (`tool_runs/2`)."""
