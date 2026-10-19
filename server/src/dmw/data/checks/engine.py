"""The embedded check engine: the kernel's `CheckEngine` on rdflib, pySHACL, `reasonable`
and pyoxigraph (docs/components/checks.md). No Java; native libraries only (Q-4, C-2).

A run executes in a worker thread. At most `maximum_concurrent_runs` run at once, so memory
is bounded by that many runs; the others wait their turn. Before each check the time budget
is checked; a check that has started cannot be stopped inside the process (Q-39).

Every requested check gets exactly one result, in request order. A failure inside one
check is that check's `cannot_run` result; an unknown library error is logged and becomes
`engine_failed`, never a pass (NFR-5).
"""

from __future__ import annotations

import asyncio
import logging
import time
from functools import partial
from importlib.metadata import version
from typing import TYPE_CHECKING, Final, final

from dmw.data.checks.check_graphs import CheckGraphs
from dmw.data.checks.competency_questions import run_competency_question_check
from dmw.data.checks.consistency import run_consistency_check, run_unsatisfiable_classes_check
from dmw.data.checks.outcomes import CheckCannotRun, RunBudget, cannot_run_result
from dmw.data.checks.shapes import run_shapes_check
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckKind,
    CheckReport,
)
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckRequest, CheckResult

ENGINE_FORMAT: Final = "dmw-embedded-checks/1"
_logger: Final = logging.getLogger(__name__)

type _PlannedCheck = tuple[str, CheckKind, Callable[[CheckGraphs], CheckResult]]


@final
class EmbeddedCheckEngine:
    __slots__ = ("_clock", "_limits", "_runs_in_progress")

    def __init__(
        self,
        limits: CheckLimits,
        *,
        maximum_concurrent_runs: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limits = limits
        self._clock = clock
        self._runs_in_progress = asyncio.Semaphore(maximum_concurrent_runs)

    async def run_checks(self, request: CheckRequest) -> CheckReport:
        async with self._runs_in_progress:
            return await asyncio.to_thread(self.run_checks_now, request)

    def run_checks_now(self, request: CheckRequest) -> CheckReport:
        """The same run, synchronously, in the calling thread."""
        budget = RunBudget(
            deadline=self._clock() + self._limits.maximum_run_seconds,
            clock=self._clock,
            maximum_run_seconds=self._limits.maximum_run_seconds,
        )
        planned = _planned_checks(request, self._limits)
        try:
            graphs = CheckGraphs((*request.model, *request.data), self._limits, budget)
        except CheckCannotRun as failure:
            results = tuple(
                cannot_run_result(check_id, kind, failure.reason, failure.message)
                for check_id, kind, _ in planned
            )
            return CheckReport(engine_description(), 0, None, results)
        results = tuple(
            _run_one(check_id, kind, run, graphs, budget) for check_id, kind, run in planned
        )
        return CheckReport(
            engine=engine_description(),
            asserted_triple_count=len(graphs.asserted),
            inferred_triple_count=graphs.closure_triple_count,
            results=results,
        )


def engine_description() -> str:
    libraries = ("pyshacl", "reasonable", "pyoxigraph", "rdflib")
    return f"{ENGINE_FORMAT} ({', '.join(f'{name} {version(name)}' for name in libraries)})"


def _planned_checks(request: CheckRequest, limits: CheckLimits) -> list[_PlannedCheck]:
    planned: list[_PlannedCheck] = [
        (check.check_id, CheckKind.SHAPES, partial(run_shapes_check, check, limits=limits))
        for check in request.shapes_checks
    ]
    planned.extend(
        (
            check.check_id,
            CheckKind.COMPETENCY_QUESTION,
            partial(run_competency_question_check, check, limits=limits),
        )
        for check in request.competency_question_checks
    )
    if request.run_consistency_checks:
        planned.append(
            (
                CONSISTENCY_CHECK_ID,
                CheckKind.CONSISTENCY,
                partial(run_consistency_check, limits=limits),
            )
        )
        planned.append(
            (
                UNSATISFIABLE_CLASSES_CHECK_ID,
                CheckKind.UNSATISFIABLE_CLASSES,
                partial(run_unsatisfiable_classes_check, limits=limits),
            )
        )
    return planned


def _run_one(
    check_id: str,
    kind: CheckKind,
    run: Callable[[CheckGraphs], CheckResult],
    graphs: CheckGraphs,
    budget: RunBudget,
) -> CheckResult:
    try:
        budget.require_time()
        return run(graphs)
    except CheckCannotRun as failure:
        return cannot_run_result(check_id, kind, failure.reason, failure.message)
    except Exception:
        _logger.exception(
            "A check failed inside the check engine.",
            extra=log_fields(check_id=check_id, check_kind=kind.value),
        )
        return cannot_run_result(
            check_id,
            kind,
            CannotRunReason.ENGINE_FAILED,
            "The check engine failed on this check; the cause is in the server log.",
        )
