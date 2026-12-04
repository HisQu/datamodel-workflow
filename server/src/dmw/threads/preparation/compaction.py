"""Context compaction methods: named, versioned, pure (workflows.md W-9).

- `none@1`: render everything at level 0.
- `fit_to_budget@1`: while the token estimate is over `maximum_input_tokens`, reduce the
  placeholders in `reduce_in_order`, one at a time, each down its own ladder. If it still
  does not fit, no turn is requested (`context_limit_exceeded`).

The step catalogue tells module B which methods and parameters exist (W-12); the report
of what was cut is part of the frozen input (T-4).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import CatalogueCompactionMethod
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.turn_entries import CompactionReport

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.process import CompactionMethod

NO_COMPACTION: Final = "none"
FIT_TO_BUDGET: Final = "fit_to_budget"
MAXIMUM_INPUT_TOKENS: Final = "maximum_input_tokens"
REDUCE_IN_ORDER: Final = "reduce_in_order"
COMPACTION_CATALOGUE: Final = (
    CatalogueCompactionMethod(
        method=NO_COMPACTION,
        version=1,
        description="Render every placeholder in full.",
        parameters_schema={"type": "object", "properties": {}, "additionalProperties": False},
    ),
    CatalogueCompactionMethod(
        method=FIT_TO_BUDGET,
        version=1,
        description="While the input is over its token budget, reduce the named placeholders "
        "in order, each down its own ladder; if it still does not fit, request no turn.",
        parameters_schema={
            "type": "object",
            "properties": {
                MAXIMUM_INPUT_TOKENS: {
                    "type": "integer",
                    "minimum": 1,
                    "description": "The token budget of the step's input.",
                },
                REDUCE_IN_ORDER: {
                    "type": "array",
                    "items": {"type": "string"},
                    "uniqueItems": True,
                    "description": "Placeholders of the step, reduced first to last.",
                },
            },
            "required": [MAXIMUM_INPUT_TOKENS, REDUCE_IN_ORDER],
            "additionalProperties": False,
        },
    ),
)
"""The methods with what they do and their parameters, for the step catalogue (W-12)."""
COMPACTION_METHODS: Final = frozenset(
    (method.method, method.version) for method in COMPACTION_CATALOGUE
)


def estimated_tokens(text: str, characters_per_token: int) -> int:
    return math.ceil(len(text) / characters_per_token)


def compact(
    method: CompactionMethod,
    ladders: Mapping[str, int],
    render: Callable[[Mapping[str, int]], str],
    *,
    characters_per_token: int,
    exempt_characters: int = 0,
) -> tuple[dict[str, int], CompactionReport]:
    """The reduction level per placeholder, and the report. `ladders` says how many
    levels each placeholder has; `render` renders the input at given levels.
    `exempt_characters`: what the input carries beside its text, such as the references a
    selection names its entries by, which the budget doesn't measure and nothing reduces. A
    level that leaves the input as it was is no reduction: it is reported as level 0."""

    def estimate_at(chosen: Mapping[str, int]) -> int:
        measured = render(chosen)
        return math.ceil(max(len(measured) - exempt_characters, 0) / characters_per_token)

    levels = dict.fromkeys(ladders, 0)
    before = estimate_at(levels)
    if (method.method, method.version) == (FIT_TO_BUDGET, 1):
        budget = _budget(method.parameters)
        estimate = before
        for name in _order(method.parameters):
            while estimate > budget and levels.get(name, 0) + 1 < ladders.get(name, 1):
                levels[name] += 1
                estimate = estimate_at(levels)
        if estimate > budget:
            raise DmwError(
                ErrorCode.CONTEXT_LIMIT_EXCEEDED,
                "The step's input does not fit its token budget, even reduced.",
                details={"estimated_tokens": estimate, "maximum_input_tokens": budget},
            )
    elif (method.method, method.version) not in COMPACTION_METHODS:
        raise DmwError(
            ErrorCode.DEFINITION_INVALID,
            f"The compaction method {method.method}@{method.version} is unknown.",
            details={"method": method.method, "version": method.version},
        )
    final = render(levels)
    for name in [name for name, level in levels.items() if level > 0]:
        if render({**levels, name: 0}) == final:
            levels[name] = 0  # its text was the same at every level it went down: nothing shortened
    after = estimate_at(levels)
    return levels, CompactionReport(
        method=method.method,
        version=method.version,
        estimated_tokens_before=before,
        estimated_tokens_after=after,
        reductions={name: level for name, level in levels.items() if level > 0},
    )


def _budget(parameters: Mapping[str, JsonValue]) -> int:
    budget = parameters.get(MAXIMUM_INPUT_TOKENS)
    if not isinstance(budget, int) or isinstance(budget, bool):
        raise DmwError(ErrorCode.DEFINITION_INVALID, "fit_to_budget@1 needs a token budget.")
    return budget


def _order(parameters: Mapping[str, JsonValue]) -> Sequence[str]:
    order = parameters.get(REDUCE_IN_ORDER)
    if not isinstance(order, list):
        return ()
    return [name for name in order if isinstance(name, str)]


def compaction_parameter_problems(
    method: str,
    version: int,
    parameters: Mapping[str, JsonValue],
    placeholder_names: frozenset[str],
) -> list[str] | None:
    """For the step catalogue: problems with a method's parameters, or `None` if the
    method does not exist."""
    if (method, version) == (NO_COMPACTION, 1):
        return [f"'{name}' is no parameter of none@1." for name in sorted(parameters)]
    if (method, version) != (FIT_TO_BUDGET, 1):
        return None
    problems = [
        f"'{name}' is no parameter of fit_to_budget@1."
        for name in sorted(set(parameters) - {MAXIMUM_INPUT_TOKENS, REDUCE_IN_ORDER})
    ]
    budget = parameters.get(MAXIMUM_INPUT_TOKENS)
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
        problems.append(f"'{MAXIMUM_INPUT_TOKENS}' must be a whole number of at least 1.")
    order = parameters.get(REDUCE_IN_ORDER)
    if not isinstance(order, list) or not all(isinstance(name, str) for name in order):
        problems.append(f"'{REDUCE_IN_ORDER}' must be a list of placeholder names.")
        return problems
    if len(set(order)) != len(order):
        problems.append(f"'{REDUCE_IN_ORDER}' names a placeholder twice.")
    problems.extend(
        f"'{REDUCE_IN_ORDER}' names '{name}', which is no placeholder of the step."
        for name in order
        if name not in placeholder_names
    )
    return problems
