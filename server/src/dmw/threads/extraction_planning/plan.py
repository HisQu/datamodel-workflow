"""Plan the batches of an extraction run (workflows.md W-14): which vitae, or which parts of
a vita, one model call reads. Pure and deterministic: the same measurements and budgets give
the same plan and the same digest, so a reviewer can freeze it before any paid call.

- A vita that fits in one call goes whole; **several small vitae** share a call, up to
  `batch_size` and the budget.
- A vita that does not fit is split **only at regest boundaries**, in order, every regest in
  exactly one part, and **its head is repeated** in every part. A part after the first waits
  for the earlier part (`depends_on`) and its budget includes an allowance for that part's
  results as context.
- A vita whose single regest, with its head, the shared prefix, the context allowance and the
  output reserve, does not fit is **unplannable**: no call is planned for it.

Sizes are estimates the caller measured (token counts); a complexity hint (at least 1)
multiplies a vita's regest cost, because dense entries need more output. Nothing here reads
the text or judges meaning.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal, cast

from dmw.kernel.json_forms import jcs_digest

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

PLAN_FORMAT: Final = "dmw-batch-plan/1"


@dataclass(frozen=True, slots=True)
class PlanSegment:
    """A segment of a vita, by reference, with its measured size in tokens."""

    reference: str
    tokens: int


@dataclass(frozen=True, slots=True)
class PlanVita:
    vita: str
    """The vita's document version reference."""
    head: PlanSegment
    regests: tuple[PlanSegment, ...]
    """The vita's regests in their original order."""
    complexity: float = 1.0
    """A hint, at least 1: how much more output a regest of this vita needs."""


@dataclass(frozen=True, slots=True)
class PlanBudget:
    context_tokens: int
    """What a call can read in all."""
    prefix_tokens: int
    """The shared, cached prefix: model context, conventions, examples."""
    output_tokens: int
    """What a call reserves for its answer."""
    earlier_context_tokens: int
    """What a part after the first reserves for the results of the earlier parts."""
    batch_size: int
    """The most vitae in one call; at least 1."""


@dataclass(frozen=True, slots=True)
class UnitVita:
    """What one unit reads of one vita."""

    vita: str
    part: int
    """This part, counting from 1."""
    parts: int
    head: str
    """The head's reference, repeated in every part as context, never as a new source."""
    regests: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PlanUnit:
    unit: str
    vitae: tuple[UnitVita, ...]
    depends_on: tuple[str, ...]
    """The units whose results this one reads as context, before it starts."""
    estimated_tokens: int
    reason: str


@dataclass(frozen=True, slots=True)
class Unplannable:
    vita: str
    reason: str


@dataclass(frozen=True, slots=True)
class BatchPlan:
    format: Literal["dmw-batch-plan/1"]
    budget: PlanBudget
    units: tuple[PlanUnit, ...]
    unplannable: tuple[Unplannable, ...]

    def plain_value(self) -> JsonValue:
        """The plan as a JSON value: what a `dmw-batch-plan/1` artifact stores."""
        return cast("JsonValue", _plain(self))

    @property
    def digest(self) -> str:
        """Stored as the artifact's `plan_digest` and compared (`sha256-jcs:`, Q-133)."""
        return jcs_digest(self.plain_value())


def plan_batches(vitae: Sequence[PlanVita], budget: PlanBudget) -> BatchPlan:
    """The plan for these vitae, in their order."""
    if budget.batch_size < 1:
        message = "batch_size is at least 1"
        raise ValueError(message)
    available = budget.context_tokens - budget.prefix_tokens - budget.output_tokens
    units: list[PlanUnit] = []
    unplannable: list[Unplannable] = []
    waiting: list[tuple[PlanVita, int]] = []  # whole vitae not yet in a unit, with their cost

    def flush() -> None:
        if not waiting:
            return
        units.append(
            PlanUnit(
                unit=f"u{len(units) + 1}",
                vitae=tuple(_whole(vita) for vita, _ in waiting),
                depends_on=(),
                estimated_tokens=sum(cost for _, cost in waiting) + budget.prefix_tokens,
                reason="whole" if len(waiting) == 1 else "several small vitae",
            )
        )
        waiting.clear()

    for vita in vitae:
        cost = _cost(vita, 0, len(vita.regests))
        if cost <= available:
            if len(waiting) == budget.batch_size or (
                waiting and sum(c for _, c in waiting) + cost > available
            ):
                flush()
            waiting.append((vita, cost))
            continue
        flush()
        parts = _parts(vita, available, budget.earlier_context_tokens)
        if isinstance(parts, Unplannable):
            unplannable.append(parts)
            continue
        previous: str | None = None
        for number, (start, end) in enumerate(parts, start=1):
            unit = f"u{len(units) + 1}"
            units.append(
                PlanUnit(
                    unit=unit,
                    vitae=(
                        UnitVita(
                            vita=vita.vita,
                            part=number,
                            parts=len(parts),
                            head=vita.head.reference,
                            regests=tuple(r.reference for r in vita.regests[start:end]),
                        ),
                    ),
                    depends_on=(previous,) if previous is not None else (),
                    estimated_tokens=_cost(vita, start, end)
                    + (budget.earlier_context_tokens if previous is not None else 0)
                    + budget.prefix_tokens,
                    reason=f"part {number} of {len(parts)}: too long for one call",
                )
            )
            previous = unit
    flush()
    return BatchPlan(
        format=PLAN_FORMAT, budget=budget, units=tuple(units), unplannable=tuple(unplannable)
    )


def _cost(vita: PlanVita, start: int, end: int) -> int:
    """The head, repeated, and the regests `start:end`, scaled by the complexity hint."""
    regests = sum(regest.tokens for regest in vita.regests[start:end])
    return vita.head.tokens + int(regests * max(vita.complexity, 1.0))


def _whole(vita: PlanVita) -> UnitVita:
    return UnitVita(
        vita=vita.vita,
        part=1,
        parts=1,
        head=vita.head.reference,
        regests=tuple(regest.reference for regest in vita.regests),
    )


def _parts(vita: PlanVita, available: int, earlier: int) -> list[tuple[int, int]] | Unplannable:
    """Consecutive regest ranges that each fit, greedily; the first part needs no earlier
    context, every later one reserves it."""
    if not vita.regests:
        return Unplannable(
            vita=vita.vita,
            reason="the head alone does not fit one call; revise the budget",
        )
    ranges: list[tuple[int, int]] = []
    start = 0
    while start < len(vita.regests):
        room = available - (earlier if ranges else 0)
        end = start
        while end < len(vita.regests) and _cost(vita, start, end + 1) <= room:
            end += 1
        if end == start:
            return Unplannable(
                vita=vita.vita,
                reason=(
                    f"regest {vita.regests[start].reference} with its head, the shared prefix, "
                    "the earlier-part context and the output reserve does not fit one call; "
                    "revise the budget or the source segmentation"
                ),
            )
        ranges.append((start, end))
        start = end
    return ranges


def _plain(value: object) -> object:
    if hasattr(value, "__slots__"):
        return {name: _plain(getattr(value, name)) for name in value.__slots__}
    if isinstance(value, tuple | list):
        return [_plain(item) for item in value]
    return value
