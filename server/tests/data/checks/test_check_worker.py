"""Spec (#281, F4; Johannes, 18 Dec: "Child process"): the check engine runs in check
workers, child processes of the server, behind the kernel's `CheckEngine` port. A run,
however long, never stalls the server's event loop; a worker that dies or overruns fails
only the run it held, never as a pass, and the next run gets a new worker; a refusal
crosses as itself. Fictional ontologies only; each worker is a process this test starts
and its engine stops."""

from __future__ import annotations

import asyncio
import subprocess
import sys
import time
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data.checks.check_worker import FRAME_HEADER_BYTES, RunChecks, frame, frame_length
from dmw.data.checks.worker_engine import ProcessCheckEngine
from dmw.data.module import CHECK_WORKER_MODULE
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckRequest,
    CheckStatus,
    RdfGraphSource,
    ReasoningProfile,
)
from dmw.kernel.config import CheckSettings, ShaclEngineName
from dmw.kernel.errors import DmwError, ErrorCode
from tests.data.checks.stand_in_check_worker import CRASH, OVERRUN, REFUSE

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable, Sequence

pytestmark = pytest.mark.asyncio

STAND_IN_WORKER: Final = (sys.executable, "-m", "tests.data.checks.stand_in_check_worker")
CHAIN_LENGTH: Final = 700
"""Classes in one subclass chain: a closure of about a quarter million triples, seconds of
pure-Python graph work."""
PAUSES: Final = 100

type StartEngine = Callable[[Sequence[str], float], ProcessCheckEngine]


def _real_worker() -> tuple[str, ...]:
    settings = CheckSettings(
        shacl_engine=ShaclEngineName.PYSHACL_OXIGRAPH,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_input_triples=100_000,
        maximum_inferred_triples=2_000_000,
        maximum_run_seconds=600,
        maximum_query_solutions=10,
        maximum_findings_per_check=10,
        maximum_checks_per_run=10,
        maximum_concurrent_runs=1,
        worker_processes=True,
        worker_idle_stop_seconds=600,
    )
    return (sys.executable, "-m", CHECK_WORKER_MODULE, settings.model_dump_json())


@pytest_asyncio.fixture
async def start_engine() -> AsyncIterator[StartEngine]:
    engines: list[ProcessCheckEngine] = []

    def start(command: Sequence[str], deadline_seconds: float) -> ProcessCheckEngine:
        engine = ProcessCheckEngine(
            command,
            description="fictional",
            cache_identity="fictional",
            workers=1,
            deadline_seconds=deadline_seconds,
        )
        engine.start()
        engines.append(engine)
        return engine

    yield start
    for engine in engines:
        await engine.stop()
        assert engine.process_ids == ()


def _request(name: str, turtle: bytes = b"", *, consistency: bool = False) -> CheckRequest:
    return CheckRequest(
        model=(RdfGraphSource(name, turtle),),
        data=(),
        shapes_checks=(),
        competency_question_checks=(),
        run_consistency_checks=consistency,
    )


def _chain(length: int = CHAIN_LENGTH) -> bytes:
    lines = ["@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> ."]
    lines += [
        f"<urn:fictional:C{index}> rdfs:subClassOf <urn:fictional:C{index + 1}> ."
        for index in range(length)
    ]
    lines.append("<urn:fictional:x> a <urn:fictional:C0> .")
    return "\n".join(lines).encode()


async def _paused_seconds() -> float:
    """How long `PAUSES` short waits on the event loop take, as an API request's I/O would."""
    started = time.perf_counter()
    for _ in range(PAUSES):
        await asyncio.sleep(0.002)
    return time.perf_counter() - started


async def test_a_long_run_never_stalls_the_event_loop(start_engine: StartEngine) -> None:
    engine = start_engine(_real_worker(), 600)
    await engine.run_checks(_request("warm-up"))  # the worker is up before anything is timed
    idle = await _paused_seconds()

    run = asyncio.create_task(engine.run_checks(_request("chain", _chain(), consistency=True)))
    during = await _paused_seconds()
    assert not run.done(), "the run ended before the probe: lengthen the chain"
    report = await run

    assert [result.status for result in report.results] == [CheckStatus.PASSED] * 2
    assert during < idle + 0.5, f"{during:.2f} s during the run, {idle:.2f} s idle"


@pytest.mark.parametrize(
    ("name", "reason", "deadline_seconds"),
    [
        (CRASH, CannotRunReason.ENGINE_FAILED, 60),
        (OVERRUN, CannotRunReason.TIME_LIMIT_EXCEEDED, 2),
    ],
    ids=["dies", "overruns"],
)
async def test_a_lost_worker_fails_its_run_and_the_next_run_gets_a_new_one(
    start_engine: StartEngine, name: str, reason: CannotRunReason, deadline_seconds: float
) -> None:
    engine = start_engine(STAND_IN_WORKER, deadline_seconds)
    first = await engine.run_checks(_request("first"))

    lost = await engine.run_checks(_request(name, consistency=True))
    lost_naming_none = await engine.run_checks(_request(name))

    assert [(r.status, r.cannot_run_reason) for r in lost.results] == [
        (CheckStatus.CANNOT_RUN, reason)
    ] * 2
    # A run that names no check is lost as a whole: its own result says so, never a pass.
    assert lost_naming_none.status is CheckStatus.CANNOT_RUN
    assert [(r.kind, r.cannot_run_reason) for r in lost_naming_none.results] == [
        (CheckKind.RUN, reason)
    ]
    following = await engine.run_checks(_request("next"))
    assert following.asserted_triple_count != first.asserted_triple_count  # another worker


async def test_a_refusal_in_the_worker_reaches_the_caller_as_itself(
    start_engine: StartEngine,
) -> None:
    engine = start_engine(STAND_IN_WORKER, 60)

    with pytest.raises(DmwError) as refused:
        await engine.run_checks(_request(REFUSE))

    assert (refused.value.code, refused.value.details) == (ErrorCode.INVALID_VALUE, {"x": 1})
    assert (await engine.run_checks(_request("next"))).asserted_triple_count > 0  # same worker


async def test_the_real_workers_refusal_reaches_the_caller_as_itself(
    start_engine: StartEngine,
) -> None:
    """The server's own worker command, not a stand-in: its frames must name the protocol's
    classes as the server imports them."""
    engine = start_engine(_real_worker(), 600)

    with pytest.raises(DmwError) as refused:
        await engine.materialise(RdfGraphSource("broken", b"this is no Turtle"))

    assert refused.value.code is ErrorCode.INVALID_VALUE
    report = await engine.run_checks(_request("small", _chain(3), consistency=True))
    assert [result.status for result in report.results] == [CheckStatus.PASSED] * 2


@pytest.mark.skipif(sys.platform == "win32", reason="the hang-up watch is POSIX's (select.poll)")
async def test_a_busy_worker_ends_as_soon_as_its_input_hangs_up() -> None:
    """No worker outlives its server: in a session of its own, a signal to the server's group
    never reaches it, so the server dying or stopping is seen only as its input closing, also
    while a run that would never end holds the main thread."""
    assert await asyncio.to_thread(_ends_when_its_input_hangs_up) == 0


def _ends_when_its_input_hangs_up() -> int | None:
    """The stand-in worker's exit code after a run that never ends and its input's close."""
    worker = subprocess.Popen(  # noqa: S603 - this test's own Python and stand-in worker
        STAND_IN_WORKER, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    assert worker.stdin is not None
    assert worker.stdout is not None
    try:
        with worker.stdout:
            ready = worker.stdout.read(FRAME_HEADER_BYTES)
            worker.stdout.read(frame_length(ready))
            worker.stdin.write(frame(RunChecks(_request(OVERRUN))))
            worker.stdin.close()  # the server's end goes away mid-run
            return worker.wait(timeout=10)
    finally:
        if worker.poll() is None:  # never leave the worker running on the test host
            worker.kill()
            worker.wait()
