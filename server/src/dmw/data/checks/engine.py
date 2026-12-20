"""The embedded check engine: the kernel's `CheckEngine`, its checks run over the run dataset
port (`dataset/ports.py`), today on its embedded adapter: rdflib, pyoxigraph, `reasonable` and
the configured SHACL engine (docs/components/checks.md). No Java; native libraries only
(Q-4, C-2).

A run executes on one of the engine's own threads, from start to end, because pyoxigraph and
`reasonable` objects may not change threads (`native_threads.py`); its datasets are opened
and closed there. The threads run between
`start` and `stop`, in the app's lifespan. At most `maximum_concurrent_runs` run at once, so
memory is bounded by that many runs; the others wait their turn. Before each check the time
budget is checked; a check that has started cannot be stopped inside the process (Q-39).

A run that asks for another profile than the engine's runs nothing: each check is
`cannot_run` (R8). Today the engine reasons in OWL 2 RL only.

A run is one pipeline (F72): the closure in the configured `ReasoningProfile` is built on
first use (`CheckGraphs`), then the consistency checks read it, then the shapes, then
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
from typing import TYPE_CHECKING, Final, Self, final

from dmw.data.checks.classification import dl_results
from dmw.data.checks.competency_questions import run_competency_question_check
from dmw.data.checks.consistency import run_consistency_check, run_unsatisfiable_classes_check
from dmw.data.checks.dataset.check_datasets import CheckDatasets
from dmw.data.checks.dataset.embedded.engine import EmbeddedEngine
from dmw.data.checks.dataset.ports import DatasetSpec
from dmw.data.checks.outcomes import CheckCannotRun, RunBudget, cannot_run_result
from dmw.data.checks.shapes import run_shapes_check
from dmw.data.checks.test_data import run_test_data_check
from dmw.data.native_workers import NativeThreads, forget_frame_locals
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    DL_CONSISTENCY_CHECK_ID,
    DL_UNSATISFIABLE_CLASSES_CHECK_ID,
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

    from dmw.data.checks.dataset.check_graphs import CheckGraphs
    from dmw.data.checks.outcomes import CheckLimits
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
        "_datasets",
        "_limits",
        "_reasoning_profile",
        "_threads",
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
        self._datasets = CheckDatasets(EmbeddedEngine(shacl_engine))
        self._reasoning_profile = reasoning_profile
        self._clock = clock
        self._threads = NativeThreads(maximum_concurrent_runs, component=CHECK_ENGINE_COMPONENT)

    @property
    def description(self) -> str:
        """The engine, its reasoning profile, its SHACL engine and library versions: the
        report's `engine`."""
        return engine_description(self._reasoning_profile, self._datasets)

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

    async def classify(self, request: CheckRequest) -> CheckReport:
        """The OWL 2 DL checks (`classification.py`) of the request's ontology as read, its
        model and held sources, in a run of their own. Both are `cannot_run`
        (`PROFILE_UNAVAILABLE`) on an engine without OWL 2 DL. For the DL run (ADR-0049
        decision 7), which gives it its own budget; until then the run's."""
        return await self._threads.run(partial(self._classify_on_engine_thread, request))

    def _classify_on_engine_thread(self, request: CheckRequest) -> CheckReport:
        if ReasoningProfile.OWL_2_DL not in self._datasets.profiles:
            message = f"This engine reasons in {self._reasoning_profile.label} only. None ran."
            return _dl_cannot_run(self.description, CannotRunReason.PROFILE_UNAVAILABLE, message)
        description = engine_description(ReasoningProfile.OWL_2_DL, self._datasets)
        sources = tuple(source.name for source in (*request.model, *request.held))
        spec = DatasetSpec(request.model, held=request.held)
        try:
            with self._datasets.open(spec, self._limits, self._budget()) as graphs:
                results = dl_results(graphs.classify(), sources, self._limits)
                return CheckReport(description, graphs.asserted_triple_count, None, results)
        except CheckCannotRun as failure:
            return _dl_cannot_run(description, failure.reason, failure.message)
        except Exception as error:
            forget_frame_locals(error)
            _logger.exception("The OWL 2 DL checks failed inside the check engine.")
            message = (
                "The check engine failed on the OWL 2 DL checks; the cause is in the server log."
            )
            return _dl_cannot_run(description, CannotRunReason.ENGINE_FAILED, message)

    def _budget(self) -> RunBudget:
        return RunBudget(
            deadline=self._clock() + self._limits.maximum_run_seconds,
            clock=self._clock,
            maximum_run_seconds=self._limits.maximum_run_seconds,
        )

    def _run_on_engine_thread(self, request: CheckRequest) -> CheckReport:
        requested = len(request.requested_check_ids())
        if requested > self._limits.maximum_checks_per_run:
            return CheckReport(self.description, 0, None, (self._too_many(requested),))
        budget = self._budget()
        planned = _planned_checks(request, self._limits)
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
            dataset = self._datasets.open(
                DatasetSpec(
                    (*request.model, *request.data),
                    request.context_graphs,
                    request.derivation_rules,
                    request.held,
                ),
                self._limits,
                budget,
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
        with (
            dataset,
            _TestDataDatasets(request, self._datasets, self._limits, budget) as test_datasets,
        ):
            results = tuple(_run_one(check, dataset, test_datasets, budget) for check in planned)
            return CheckReport(
                engine=self.description,
                asserted_triple_count=dataset.asserted_triple_count,
                inferred_triple_count=dataset.closure_triple_count,
                results=results,
            )

    async def materialise(self, source: RdfGraphSource) -> MaterialisedGraph:
        """`NativeComponentUnavailableError` unless the engine is running."""
        return await self._threads.run(partial(self._materialise_on_engine_thread, source))

    def _materialise_on_engine_thread(self, source: RdfGraphSource) -> MaterialisedGraph:
        budget = self._budget()
        try:
            with self._datasets.open(DatasetSpec((source,)), self._limits, budget) as dataset:
                turtle = dataset.closure_turtle()
                return MaterialisedGraph(
                    turtle=turtle,
                    engine=self.description,
                    asserted_triple_count=dataset.asserted_triple_count,
                    inferred_triple_count=dataset.closure_triple_count or 0,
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
        return await self._threads.run(partial(self._derive_on_engine_thread, model, data, rules))

    def _derive_on_engine_thread(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        budget = self._budget()
        try:
            with self._datasets.open(
                DatasetSpec((*model, *data), (), rules), self._limits, budget
            ) as dataset:
                return DerivedGraph(n_triples=dataset.derived_n_triples(data))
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


def engine_description(profile: ReasoningProfile, datasets: CheckDatasets) -> str:
    return f"{ENGINE_FORMAT} (reasoning {profile}; {datasets.description})"


def _planned_checks(request: CheckRequest, limits: CheckLimits) -> list[_PlannedCheck]:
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
            partial(run_shapes_check, check, limits=limits),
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
class _TestDataDatasets:
    """The dataset of each test data, the model plus that data, opened on first use and closed
    with the run."""

    __slots__ = ("_budget", "_built", "_datasets", "_limits", "_request", "_sources")

    def __init__(
        self,
        request: CheckRequest,
        datasets: CheckDatasets,
        limits: CheckLimits,
        budget: RunBudget,
    ) -> None:
        self._request = request
        self._datasets = datasets
        self._limits = limits
        self._budget = budget
        self._sources = {check.check_id: check.data for check in request.test_data_checks}
        self._built: dict[str, CheckGraphs] = {}

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        for dataset in self._built.values():
            dataset.close()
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
        built = self._datasets.open(
            DatasetSpec(
                (*self._request.model, source),
                self._request.context_graphs,
                self._request.derivation_rules,
                self._request.held,
            ),
            self._limits,
            self._budget,
        )
        self._built[check_id] = built
        return built


def _run_one(
    check: _PlannedCheck,
    dataset: CheckGraphs,
    test_datasets: _TestDataDatasets,
    budget: RunBudget,
) -> CheckResult:
    try:
        budget.require_time()
        checked = dataset if check.test_data is None else test_datasets.of(check.test_data)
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


def _dl_cannot_run(description: str, reason: CannotRunReason, message: str) -> CheckReport:
    """Both OWL 2 DL checks `cannot_run` for one reason."""
    checks = (
        (DL_CONSISTENCY_CHECK_ID, CheckKind.CONSISTENCY),
        (DL_UNSATISFIABLE_CLASSES_CHECK_ID, CheckKind.UNSATISFIABLE_CLASSES),
    )
    return CheckReport(
        description,
        0,
        None,
        tuple(cannot_run_result(check_id, kind, reason, message) for check_id, kind in checks),
    )


def _titled(result: CheckResult, check: _PlannedCheck) -> CheckResult:
    return result if check.title is None else replace(result, title=check.title)
