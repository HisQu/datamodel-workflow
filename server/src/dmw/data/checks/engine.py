"""The embedded check engine: the kernel's `CheckEngine` on rdflib, pyoxigraph, `reasonable`
and the configured SHACL engine (docs/components/checks.md). No Java; native libraries only
(Q-4, C-2).

A run executes on one of the engine's own threads, from start to end, because pyoxigraph and
`reasonable` objects may not change threads (`native_threads.py`). The threads run between
`start` and `stop`, in the app's lifespan. At most `maximum_concurrent_runs` run at once, so
memory is bounded by that many runs; the others wait their turn. Before each check the time
budget is checked; a check that has started cannot be stopped inside the process (Q-39).

A run that asks for another profile than the engine's runs nothing: each check is
`cannot_run` (R8). Today the engine reasons in OWL 2 RL only.

A run is one pipeline (F72): the closure in the configured `ReasoningProfile` is built on
first use (`CheckGraphs.closure`), then the consistency checks read it, then the shapes, then
the test data, then the competency questions, each on the closure or the asserted graph as it
asks. Each test data has graphs of its own, the model and that data only (X-05), built when
its first check needs them; a question asked over test data reads those.

Every requested check gets exactly one result, in request order, carrying the check's title.
A failure inside one check is that check's `cannot_run` result; an unknown library error is
logged and becomes `engine_failed`, never a pass (NFR-5).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace
from functools import partial
from importlib.metadata import version
from typing import TYPE_CHECKING, Final, Self, final

from dmw.data.checks.check_graphs import CheckGraphs
from dmw.data.checks.competency_questions import run_competency_question_check
from dmw.data.checks.consistency import run_consistency_check, run_unsatisfiable_classes_check
from dmw.data.checks.held_graphs import HeldVocabularyCache
from dmw.data.checks.outcomes import CheckCannotRun, RunBudget, cannot_run_result
from dmw.data.checks.shacl.validators import library_versions, shacl_validator
from dmw.data.checks.shapes import run_shapes_check
from dmw.data.checks.test_data import run_test_data_check
from dmw.data.native_workers import NativeThreads, forget_frame_locals
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckKind,
    CheckReport,
    DerivedGraph,
    MaterialisedGraph,
    ReasoningProfile,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.data.checks.check_graphs import HeldVocabularies
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.data.checks.shacl.validators import ShaclValidator
    from dmw.data.native_workers import NativeThreadsState
    from dmw.kernel.checks import CheckRequest, CheckResult, DerivationRule, RdfGraphSource
    from dmw.kernel.config import ShaclEngineName

ENGINE_FORMAT: Final = "dmw-embedded-checks/2"
"""`/2`: titles, test data, and questions that are not checked (H-01, X-05); a stored
report of `/1` is never reused for a `/2` request (`cache_identity`)."""
RUN_CHECK_ID: Final = "run"
"""The ID of the one result of a run refused before any check ran."""
CHECK_ENGINE_COMPONENT: Final = "check-engine"
_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _PlannedCheck:
    check_id: str
    kind: CheckKind
    run: Callable[[CheckGraphs], CheckResult]
    title: str | None = None
    test_data: str | None = None
    """The test data whose graphs it reads; `None`: the request's model and data."""


@final
class EmbeddedCheckEngine:
    __slots__ = (
        "_clock",
        "_held_vocabularies",
        "_limits",
        "_reasoning_profile",
        "_threads",
        "_validator",
    )

    def __init__(
        self,
        limits: CheckLimits,
        *,
        shacl_engine: ShaclEngineName,
        reasoning_profile: ReasoningProfile,
        maximum_concurrent_runs: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if reasoning_profile is not ReasoningProfile.OWL_2_RL:
            raise DmwError(
                ErrorCode.CONFIGURATION_INVALID,
                f"The embedded check engine reasons in OWL 2 RL only, not {reasoning_profile.label}"
                " (data.checks.reasoning_profile).",
            )
        self._limits = limits
        self._validator = shacl_validator(shacl_engine)
        self._held_vocabularies = HeldVocabularyCache()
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
        return await self._threads.run(partial(self.run_checks_now, request))

    def run_checks_now(self, request: CheckRequest) -> CheckReport:
        """The run on the calling thread, which creates and frees every native object of it:
        an engine thread here, or a check worker's own thread (`worker_engine.py`)."""
        requested = len(request.requested_check_ids())
        if requested > self._limits.maximum_checks_per_run:
            return CheckReport(self.description, 0, None, (self._too_many(requested),))
        budget = RunBudget(
            deadline=self._clock() + self._limits.maximum_run_seconds,
            clock=self._clock,
            maximum_run_seconds=self._limits.maximum_run_seconds,
        )
        planned = _planned_checks(request, self._limits, self._validator)
        wanted = request.reasoning_profile
        if wanted is not None and wanted is not self._reasoning_profile:
            message = (
                f"The checks were asked to reason in {wanted.label}; this engine reasons in "
                f"{self._reasoning_profile.label} only. None ran."
            )
            return CheckReport(
                self.description,
                0,
                None,
                tuple(
                    _titled(
                        cannot_run_result(
                            check.check_id,
                            check.kind,
                            CannotRunReason.PROFILE_UNAVAILABLE,
                            message,
                        ),
                        check,
                    )
                    for check in planned
                ),
            )
        try:
            held = self._held_vocabularies.of(
                request.held, request.derivation_rules, self._limits, budget
            )
            graphs = CheckGraphs(
                (*request.model, *request.data),
                self._limits,
                budget,
                request.context_graphs,
                request.derivation_rules,
                held=held,
            )
        except CheckCannotRun as failure:
            results = tuple(
                _titled(
                    cannot_run_result(check.check_id, check.kind, failure.reason, failure.message),
                    check,
                )
                for check in planned
            )
            return CheckReport(self.description, 0, None, results)
        with graphs, _TestDataGraphs(request, self._limits, budget, held) as test_graphs:
            results = tuple(_run_one(check, graphs, test_graphs, budget) for check in planned)
            return CheckReport(
                engine=self.description,
                asserted_triple_count=len(graphs.asserted),
                inferred_triple_count=graphs.closure_triple_count,
                results=results,
            )

    async def materialise(self, source: RdfGraphSource) -> MaterialisedGraph:
        """`NativeComponentUnavailableError` unless the engine is running."""
        return await self._threads.run(partial(self.materialise_now, source))

    def materialise_now(self, source: RdfGraphSource) -> MaterialisedGraph:
        """As `run_checks_now`, on the calling thread."""
        budget = RunBudget(
            deadline=self._clock() + self._limits.maximum_run_seconds,
            clock=self._clock,
            maximum_run_seconds=self._limits.maximum_run_seconds,
        )
        try:
            with CheckGraphs((source,), self._limits, budget) as graphs:
                turtle = graphs.closure_turtle()
                return MaterialisedGraph(
                    turtle=turtle,
                    engine=self.description,
                    asserted_triple_count=len(graphs.asserted),
                    inferred_triple_count=graphs.closure_triple_count or 0,
                )
        except CheckCannotRun as failure:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED
                if failure.reason is not CannotRunReason.INVALID_INPUT
                else ErrorCode.INVALID_VALUE,
                failure.message,
                details={"reason": failure.reason.value, "graph": source.name},
            ) from None

    async def derive(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        """`NativeComponentUnavailableError` unless the engine is running."""
        return await self._threads.run(partial(self.derive_now, model, data, rules))

    def derive_now(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        """As `run_checks_now`, on the calling thread."""
        budget = RunBudget(
            deadline=self._clock() + self._limits.maximum_run_seconds,
            clock=self._clock,
            maximum_run_seconds=self._limits.maximum_run_seconds,
        )
        try:
            with CheckGraphs((*model, *data), self._limits, budget, (), rules) as graphs:
                return DerivedGraph(n_triples=graphs.derived_n_triples(data))
        except CheckCannotRun as failure:
            return DerivedGraph(n_triples=b"", problem=failure.message)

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
    """The pipeline's order (F72): consistency on the closure, shapes, test data, questions."""
    planned: list[_PlannedCheck] = []
    if request.run_consistency_checks:
        planned.append(
            _PlannedCheck(
                CONSISTENCY_CHECK_ID,
                CheckKind.CONSISTENCY,
                partial(run_consistency_check, limits=limits),
            )
        )
        planned.append(
            _PlannedCheck(
                UNSATISFIABLE_CLASSES_CHECK_ID,
                CheckKind.UNSATISFIABLE_CLASSES,
                partial(run_unsatisfiable_classes_check, limits=limits),
            )
        )
    planned.extend(
        _PlannedCheck(
            check.check_id,
            CheckKind.SHAPES,
            partial(run_shapes_check, check, limits=limits, validator=validator),
            title=check.title,
        )
        for check in request.shapes_checks
    )
    planned.extend(
        _PlannedCheck(
            check.check_id,
            CheckKind.TEST_DATA,
            partial(
                run_test_data_check,
                check,
                shapes_checks=request.shapes_checks,
                limits=limits,
                validator=validator,
            ),
            title=check.title,
            test_data=check.check_id,
        )
        for check in request.test_data_checks
    )
    planned.extend(
        _PlannedCheck(
            check.check_id,
            CheckKind.COMPETENCY_QUESTION,
            partial(run_competency_question_check, check, limits=limits),
            title=check.title,
            test_data=check.test_data,
        )
        for check in request.competency_question_checks
    )
    return planned


@final
class _TestDataGraphs:
    """The graphs of each test data, the model plus that data, built on first use and closed
    with the run."""

    __slots__ = ("_budget", "_built", "_held", "_limits", "_request", "_sources")

    def __init__(
        self,
        request: CheckRequest,
        limits: CheckLimits,
        budget: RunBudget,
        held: HeldVocabularies | None,
    ) -> None:
        self._request = request
        self._limits = limits
        self._budget = budget
        self._held = held
        self._sources = {check.check_id: check.data for check in request.test_data_checks}
        self._built: dict[str, CheckGraphs] = {}

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        for graphs in self._built.values():
            graphs.close()
        self._built.clear()

    def of(self, check_id: str) -> CheckGraphs:
        built = self._built.get(check_id)
        if built is not None:
            return built
        source = self._sources.get(check_id)
        if source is None:
            raise CheckCannotRun(
                CannotRunReason.INVALID_INPUT,
                f"The check is asked over test data {check_id}, which the request lacks.",
            )
        built = CheckGraphs(
            (*self._request.model, source),
            self._limits,
            self._budget,
            self._request.context_graphs,
            self._request.derivation_rules,
            held=self._held,
        )
        self._built[check_id] = built
        return built


def _run_one(
    check: _PlannedCheck,
    graphs: CheckGraphs,
    test_graphs: _TestDataGraphs,
    budget: RunBudget,
) -> CheckResult:
    try:
        budget.require_time()
        checked = graphs if check.test_data is None else test_graphs.of(check.test_data)
        return _titled(check.run(checked), check)
    except CheckCannotRun as failure:
        return _titled(
            cannot_run_result(check.check_id, check.kind, failure.reason, failure.message), check
        )
    except Exception as error:
        forget_frame_locals(error)
        _logger.exception(
            "A check failed inside the check engine.",
            extra=log_fields(check_id=check.check_id, check_kind=check.kind.value),
        )
        return _titled(
            cannot_run_result(
                check.check_id,
                check.kind,
                CannotRunReason.ENGINE_FAILED,
                "The check engine failed on this check; the cause is in the server log.",
            ),
            check,
        )


def _titled(result: CheckResult, check: _PlannedCheck) -> CheckResult:
    return result if check.title is None else replace(result, title=check.title)
