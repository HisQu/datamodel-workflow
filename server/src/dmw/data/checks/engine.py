"""The embedded check engine: the kernel's `CheckEngine` on rdflib, pyoxigraph, `reasonable`
and the configured SHACL engine (docs/components/checks.md). No Java; native libraries only
(Q-4, C-2).

A run executes on one of the engine's own threads, from start to end, because pyoxigraph and
`reasonable` objects may not change threads (`native_threads.py`). The threads run between
`start` and `stop`, in the app's lifespan. At most `maximum_concurrent_runs` run at once, so
memory is bounded by that many runs; the others wait their turn. Before each check the time
budget is checked; a check that has started cannot be stopped inside the process (Q-39).

A run is one pipeline (F72): the closure in the configured `ReasoningProfile` is built on
first use (`CheckGraphs.closure`), then the consistency checks read it, then the shapes, then
the competency questions, each on the closure or the asserted graph as it asks.

Every requested check gets exactly one result, in request order. A failure inside one
check is that check's `cannot_run` result; an unknown library error is logged and becomes
`engine_failed`, never a pass (NFR-5).
"""

from __future__ import annotations

import logging
import time
from functools import partial
from importlib.metadata import version
from typing import TYPE_CHECKING, Final, final

from dmw.data.checks.check_graphs import CheckGraphs
from dmw.data.checks.competency_questions import run_competency_question_check
from dmw.data.checks.consistency import run_consistency_check, run_unsatisfiable_classes_check
from dmw.data.checks.outcomes import CheckCannotRun, RunBudget, cannot_run_result
from dmw.data.checks.shacl.validators import library_versions, shacl_validator
from dmw.data.checks.shapes import run_shapes_check
from dmw.data.native_workers import NativeThreads, forget_frame_locals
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
    from dmw.data.checks.shacl.validators import ShaclValidator
    from dmw.data.native_workers import NativeThreadsState
    from dmw.kernel.checks import CheckRequest, CheckResult, ReasoningProfile
    from dmw.kernel.config import ShaclEngineName

ENGINE_FORMAT: Final = "dmw-embedded-checks/1"
RUN_CHECK_ID: Final = "run"
"""The ID of the one result of a run refused before any check ran."""
CHECK_ENGINE_COMPONENT: Final = "check-engine"
_logger: Final = logging.getLogger(__name__)

type _PlannedCheck = tuple[str, CheckKind, Callable[[CheckGraphs], CheckResult]]


@final
class EmbeddedCheckEngine:
    __slots__ = ("_clock", "_limits", "_reasoning_profile", "_threads", "_validator")

    def __init__(
        self,
        limits: CheckLimits,
        *,
        shacl_engine: ShaclEngineName,
        reasoning_profile: ReasoningProfile,
        maximum_concurrent_runs: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limits = limits
        self._validator = shacl_validator(shacl_engine)
        self._reasoning_profile = reasoning_profile
        self._clock = clock
        self._threads = NativeThreads(maximum_concurrent_runs, component=CHECK_ENGINE_COMPONENT)

    @property
    def description(self) -> str:
        """The engine, its reasoning profile, its SHACL engine and library versions: the
        report's `engine`."""
        return engine_description(self._reasoning_profile, self._validator)

    @property
    def cache_identity(self) -> str:
        """What a stored report depends on besides the request: the description and the
        limits. Fixed for the engine's life."""
        limits = self._limits
        return (
            f"{self.description}; limits input={limits.maximum_input_triples} "
            f"inferred={limits.maximum_inferred_triples} "
            f"seconds={limits.maximum_run_seconds:g} "
            f"solutions={limits.maximum_query_solutions} "
            f"findings={limits.maximum_findings_per_check} "
            f"checks={limits.maximum_checks_per_run}"
        )

    @property
    def state(self) -> NativeThreadsState:
        return self._threads.state

    def start(self) -> None:
        self._threads.start()

    async def stop(self) -> None:
        """Refuse new runs; return when the accepted ones have ended."""
        await self._threads.stop()

    async def run_checks(self, request: CheckRequest) -> CheckReport:
        """`NativeComponentUnavailableError` unless the engine is running."""
        return await self._threads.run(partial(self._run_on_engine_thread, request))

    def _run_on_engine_thread(self, request: CheckRequest) -> CheckReport:
        requested = len(request.requested_check_ids())
        if requested > self._limits.maximum_checks_per_run:
            return CheckReport(self.description, 0, None, (self._too_many(requested),))
        budget = RunBudget(
            deadline=self._clock() + self._limits.maximum_run_seconds,
            clock=self._clock,
            maximum_run_seconds=self._limits.maximum_run_seconds,
        )
        planned = _planned_checks(request, self._limits, self._validator)
        try:
            graphs = CheckGraphs(
                (*request.model, *request.data), self._limits, budget, request.context_graphs
            )
        except CheckCannotRun as failure:
            results = tuple(
                cannot_run_result(check_id, kind, failure.reason, failure.message)
                for check_id, kind, _ in planned
            )
            return CheckReport(self.description, 0, None, results)
        with graphs:
            results = tuple(
                _run_one(check_id, kind, run, graphs, budget) for check_id, kind, run in planned
            )
            return CheckReport(
                engine=self.description,
                asserted_triple_count=len(graphs.asserted),
                inferred_triple_count=graphs.closure_triple_count,
                results=results,
            )

    def _too_many(self, requested: int) -> CheckResult:
        """One compact result, never a partial run: none of the requested checks ran."""
        limit = self._limits.maximum_checks_per_run
        return cannot_run_result(
            RUN_CHECK_ID,
            CheckKind.RUN,
            CannotRunReason.TOO_MANY_CHECKS,
            f"{requested:,} checks were requested, more than the {limit:,} one run may hold "
            f"(data.checks.maximum_checks_per_run). None ran: {requested:,} omitted.",
        )


def engine_description(profile: ReasoningProfile, validator: ShaclValidator) -> str:
    versions = (
        *library_versions(validator),
        *(f"{name} {version(name)}" for name in ("reasonable", "pyoxigraph", "rdflib")),
    )
    return (
        f"{ENGINE_FORMAT} (reasoning {profile}; SHACL engine {validator.engine}; "
        f"{', '.join(versions)})"
    )


def _planned_checks(
    request: CheckRequest, limits: CheckLimits, validator: ShaclValidator
) -> list[_PlannedCheck]:
    """The pipeline's order (F72): consistency on the closure, shapes, questions."""
    planned: list[_PlannedCheck] = []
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
    planned.extend(
        (
            check.check_id,
            CheckKind.SHAPES,
            partial(run_shapes_check, check, limits=limits, validator=validator),
        )
        for check in request.shapes_checks
    )
    planned.extend(
        (
            check.check_id,
            CheckKind.COMPETENCY_QUESTION,
            partial(run_competency_question_check, check, limits=limits),
        )
        for check in request.competency_question_checks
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
    except Exception as error:
        forget_frame_locals(error)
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
