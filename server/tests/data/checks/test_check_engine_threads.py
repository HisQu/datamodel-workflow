"""The check engine's threads: the lifecycle that starts and stops them, and the rule that
pyoxigraph and `reasonable` objects never reach another thread (they are "unsendable":
freeing one elsewhere is a `RuntimeError` reported as an unraisable exception). Fictional
ontologies only."""

from __future__ import annotations

import asyncio
import gc
import logging
import sys
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, override

import pyoxigraph
import pytest
import pytest_asyncio

import dmw.data.checks.engine as engine_module
from dmw.data import (
    CheckLimits,
    EmbeddedCheckEngine,
    NativeComponentUnavailableError,
    NativeThreadsState,
    open_data_module,
)
from dmw.data.checks.competency_questions import run_competency_question_check
from dmw.data.native_workers import native_thread_name_prefix
from dmw.kernel.checks import (
    CannotRunReason,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.data.shacl_engines import ENGINE_UNDER_TEST
from tests.fictional_ontologies import (
    CLASS_LABEL_SHAPES_TURTLE,
    CORE_TURTLE,
    EXAMPLES_TURTLE,
    PERSONS_QUERY,
)
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Iterator
    from pathlib import Path

    from dmw.data.checks.check_graphs import CheckGraphs
    from dmw.kernel.checks import CheckReport, CheckResult

pytestmark = pytest.mark.asyncio

LIMITS: Final = CheckLimits(
    maximum_input_triples=1_000,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=5,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)
SMALL_CLOSURE: Final = CheckLimits(
    maximum_input_triples=1_000,
    maximum_inferred_triples=10,
    maximum_run_seconds=60,
    maximum_query_solutions=5,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)
MODEL: Final = (
    RdfGraphSource(name="core", turtle=CORE_TURTLE.encode()),
    RdfGraphSource(name="examples", turtle=EXAMPLES_TURTLE.encode()),
)
RUNS_PER_REQUEST: Final = 20


def _request(*queries: str, consistency: bool = True) -> CheckRequest:
    return CheckRequest(
        model=MODEL,
        data=(),
        shapes_checks=(
            ShapesCheck(
                check_id="labels",
                shapes=RdfGraphSource("labels", CLASS_LABEL_SHAPES_TURTLE.encode()),
                inference=InferenceMode.OWL_2_RL,
            ),
        ),
        competency_question_checks=tuple(
            CompetencyQuestionCheck(
                check_id=f"question-{index}",
                title=f"question-{index}",
                query=query,
                expected=None,
                inference=InferenceMode.OWL_2_RL,
            )
            for index, query in enumerate(queries)
        ),
        run_consistency_checks=consistency,
    )


@pytest_asyncio.fixture
async def start_engine() -> AsyncIterator[Callable[[CheckLimits], EmbeddedCheckEngine]]:
    """Starts engines; stops those still running when the test ends."""
    engines: list[EmbeddedCheckEngine] = []

    def start(limits: CheckLimits) -> EmbeddedCheckEngine:
        engine = EmbeddedCheckEngine(
            limits,
            shacl_engine=ENGINE_UNDER_TEST.engine,
            reasoning_profile=ReasoningProfile.OWL_2_RL,
            maximum_concurrent_runs=1,
        )
        engine.start()
        engines.append(engine)
        return engine

    yield start
    for engine in engines:
        if engine.state is NativeThreadsState.RUNNING:
            await engine.stop()


@pytest.fixture
def engine(start_engine: Callable[[CheckLimits], EmbeddedCheckEngine]) -> EmbeddedCheckEngine:
    return start_engine(LIMITS)


class _RetainingHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    @override
    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def _failing_check(
    check: CompetencyQuestionCheck, graphs: CheckGraphs, limits: CheckLimits
) -> CheckResult:
    """An unknown library error while a query's solutions are held in a local variable."""
    solutions = graphs.sparql_store().query(PERSONS_QUERY)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    message = f"Simulated library failure in {check.check_id} ({limits.maximum_query_solutions})."
    raise RuntimeError(message)


@contextmanager
def _unraisable_when_collected_on_this_thread() -> Iterator[list[sys.UnraisableHookArgs]]:
    """Inside, automatic garbage collection is off, so a native object left in a reference
    cycle outlives its run. On exit everything is collected on the test's own thread; the
    list then holds the unraisable exceptions that freeing raised."""
    unraisable: list[sys.UnraisableHookArgs] = []
    previous_hook = sys.unraisablehook
    sys.unraisablehook = unraisable.append
    gc.collect()
    gc.disable()
    try:
        yield unraisable
    finally:
        gc.enable()
        gc.collect()
        sys.unraisablehook = previous_hook


async def _run_repeatedly(engine: EmbeddedCheckEngine, request: CheckRequest) -> CheckReport:
    reports = [await engine.run_checks(request) for _ in range(RUNS_PER_REQUEST)]
    return reports[-1]


@pytest.mark.parametrize(
    "request_to_run",
    [
        pytest.param(_request(PERSONS_QUERY), id="every kind of check, all pass or fail"),
        pytest.param(
            _request("SELECT * WHERE { ?s ?p ?o }", "SELECT WHERE {"),
            id="queries that cannot run: too many results, syntax",
        ),
    ],
)
async def test_no_native_object_is_freed_on_another_thread(
    engine: EmbeddedCheckEngine, request_to_run: CheckRequest
) -> None:
    with _unraisable_when_collected_on_this_thread() as unraisable:
        await _run_repeatedly(engine, request_to_run)

    assert unraisable == []


async def test_a_closure_over_the_limit_frees_its_reasoner_on_the_engine_thread(
    start_engine: Callable[[CheckLimits], EmbeddedCheckEngine],
) -> None:
    engine = start_engine(SMALL_CLOSURE)
    request = _request(PERSONS_QUERY)

    with _unraisable_when_collected_on_this_thread() as unraisable:
        report = await _run_repeatedly(engine, request)

    assert unraisable == []
    assert {result.cannot_run_reason for result in report.results} == {
        CannotRunReason.INFERENCE_TOO_LARGE
    }


async def test_a_logged_engine_failure_keeps_no_native_object_alive(
    engine: EmbeddedCheckEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engine_module, "run_competency_question_check", _failing_check)
    # A handler that keeps its records, as a log buffer would, outside pytest's capture.
    retained = _RetainingHandler()
    engine_logger = logging.getLogger(engine_module.__name__)
    monkeypatch.setattr(engine_logger, "propagate", False)
    engine_logger.addHandler(retained)
    request = _request(PERSONS_QUERY, consistency=False)

    try:
        with _unraisable_when_collected_on_this_thread() as unraisable:
            report = await _run_repeatedly(engine, request)
            logged = len(retained.records)
            retained.records.clear()  # the last references to the failures' tracebacks
    finally:
        engine_logger.removeHandler(retained)

    assert unraisable == []
    assert logged == RUNS_PER_REQUEST
    assert report.results[1].cannot_run_reason is CannotRunReason.ENGINE_FAILED


async def test_every_run_executes_on_the_one_engine_thread(
    engine: EmbeddedCheckEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    threads: list[threading.Thread] = []

    def recording_check(
        check: CompetencyQuestionCheck, graphs: CheckGraphs, limits: CheckLimits
    ) -> CheckResult:
        threads.append(threading.current_thread())
        return run_competency_question_check(check, graphs, limits)

    monkeypatch.setattr(engine_module, "run_competency_question_check", recording_check)

    await asyncio.gather(*(engine.run_checks(_request(PERSONS_QUERY)) for _ in range(5)))

    assert len(threads) == 5
    assert len(set(threads)) == 1
    assert threads[0].name.startswith(native_thread_name_prefix("check-engine"))
    assert threads[0] is not threading.current_thread()


async def test_an_engine_that_is_not_running_refuses_work() -> None:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    request = _request(PERSONS_QUERY)

    with pytest.raises(NativeComponentUnavailableError) as not_started:
        await engine.run_checks(request)
    engine.start()
    await engine.stop()
    with pytest.raises(NativeComponentUnavailableError) as stopped:
        await engine.run_checks(request)

    assert not_started.value.state is NativeThreadsState.NOT_STARTED
    assert stopped.value.state is NativeThreadsState.STOPPED
    assert stopped.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE


async def test_an_engine_starts_once() -> None:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    await engine.stop()

    with pytest.raises(IllegalStateTransitionError):
        engine.start()


async def test_stopping_lets_the_accepted_runs_finish() -> None:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    accepted = asyncio.create_task(engine.run_checks(_request(PERSONS_QUERY)))
    await asyncio.sleep(0)  # the task submits its run and waits for it

    stopping = asyncio.create_task(engine.stop())
    report = await accepted
    await stopping

    assert report.results
    assert CheckStatus.CANNOT_RUN not in {result.status for result in report.results}
    assert engine.state is NativeThreadsState.STOPPED


async def test_the_data_module_runs_its_engine_while_it_is_open(tmp_path: Path) -> None:
    settings = settings_with_local_configuration(tmp_path, "")

    async with (
        open_mongo_database_connection(settings.mongo) as connection,
        open_data_module(
            settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
        ) as data,
    ):
        state_while_open = data.check_engine.state
        store_while_open = data.knowledge.store.state
    state_after = data.check_engine.state

    assert (state_while_open, store_while_open, state_after, data.knowledge.store.state) == (
        NativeThreadsState.RUNNING,
        NativeThreadsState.RUNNING,
        NativeThreadsState.STOPPED,
        NativeThreadsState.STOPPED,
    )
