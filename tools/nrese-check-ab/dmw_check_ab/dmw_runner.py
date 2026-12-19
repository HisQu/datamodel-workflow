"""DMW's check engine on one case, in its own process: `python -m dmw_check_ab.dmw_runner
CASE_ID engine|phases`. Prints one `SideRun` as JSON.

`engine` runs the real engine (`EmbeddedCheckEngine.run_checks`) on a request that asks for
the consistency and unsatisfiable-classes checks and nothing else; it gives the cost the
server pays. `phases` runs the same steps by hand with a clock between them, to say where
the time goes. Peak memory is the process's high-water mark, so each mode and case has a
process of its own; the memory before the run (Python and the libraries) is in `detail`.
"""

from __future__ import annotations

import asyncio
import sys
import time
from typing import TYPE_CHECKING, Final

from dmw.data.checks.consistency import run_consistency_check, run_unsatisfiable_classes_check
from dmw.data.checks.dataset.check_datasets import CheckDatasets
from dmw.data.checks.dataset.embedded.engine import EmbeddedEngine
from dmw.data.checks.dataset.ports import DatasetSpec
from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits, RunBudget
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CheckReport,
    CheckRequest,
    CheckResult,
    CheckStatus,
    InferenceMode,
    ReasoningProfile,
)
from dmw.kernel.config import ShaclEngineName

from dmw_check_ab.cases import Case, build_case
from dmw_check_ab.process_stats import peak_memory_mib
from dmw_check_ab.results import Cost, PhaseSeconds, SideRun, Verdict

if TYPE_CHECKING:
    from collections.abc import Callable

LIMITS: Final = CheckLimits(
    maximum_input_triples=2_000_000,
    maximum_inferred_triples=10_000_000,
    maximum_run_seconds=3_600,
    maximum_query_solutions=100_000,
    maximum_findings_per_check=100_000,
    maximum_checks_per_run=1_000,
)
"""Generous: the harness measures the work, it does not test the engine's limits."""
_ANGLE_BRACKETS: Final = "<>"
_NOTHING: Final = "http://www.w3.org/2002/07/owl#Nothing"


def verdict_of(
    consistency: CheckResult,
    unsatisfiable: CheckResult,
    *,
    asserted: int,
    closure: int | None,
) -> Verdict:
    """DMW's two reasoning checks as the comparison's terms."""
    decided = (
        consistency.status is not CheckStatus.CANNOT_RUN
        and unsatisfiable.status is not CheckStatus.CANNOT_RUN
    )
    classes = {
        (finding.focus or "").strip(_ANGLE_BRACKETS)
        for finding in unsatisfiable.findings
        if finding.focus is not None
    }
    notes = tuple(
        result.summary
        for result in (consistency, unsatisfiable)
        if result.status is CheckStatus.CANNOT_RUN
    )
    return Verdict(
        consistent=consistency.status is CheckStatus.PASSED if decided else None,
        unsatisfiable_classes=tuple(sorted(classes - {_NOTHING})),
        contradiction_rules=tuple(
            sorted({finding.rule for finding in consistency.findings if finding.rule is not None})
        ),
        asserted_triples=asserted,
        closure_triples=closure,
        inferred_triples=None if closure is None else closure - asserted,
        complete=decided,
        notes=notes,
    )


def _report_verdict(report: CheckReport) -> Verdict:
    by_id = {result.check_id: result for result in report.results}
    return verdict_of(
        by_id[CONSISTENCY_CHECK_ID],
        by_id[UNSATISFIABLE_CLASSES_CHECK_ID],
        asserted=report.asserted_triple_count,
        closure=report.inferred_triple_count,
    )


async def _run_engine(case: Case) -> tuple[Verdict, str]:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ShaclEngineName.PYSHACL_OXIGRAPH,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=case.model,
                data=case.data,
                shapes_checks=(),
                competency_question_checks=(),
                run_consistency_checks=True,
            )
        )
    finally:
        await engine.stop()
    return _report_verdict(report), report.engine


def _run_phases(case: Case) -> tuple[Verdict, tuple[PhaseSeconds, ...]]:
    clock = time.perf_counter
    budget = RunBudget(
        deadline=time.monotonic() + LIMITS.maximum_run_seconds,
        clock=time.monotonic,
        maximum_run_seconds=LIMITS.maximum_run_seconds,
    )
    phases: list[PhaseSeconds] = []

    def timed[T](name: str, step: Callable[[], T]) -> T:
        started = clock()
        done = step()
        phases.append(PhaseSeconds(name=name, seconds=clock() - started))
        return done

    datasets = CheckDatasets(EmbeddedEngine(ShaclEngineName.PYSHACL_OXIGRAPH))
    graphs = timed(
        "parse and merge (rdflib)",
        lambda: datasets.open(DatasetSpec(case.sources), LIMITS, budget),
    )
    with graphs:
        timed("OWL 2 RL closure (reasonable, bookkeeping filtered)", graphs.closure)
        timed(
            "closure staged for queries",
            lambda: graphs.graph_for(InferenceMode.OWL_2_RL),
        )
        consistency = timed(
            "consistency: 8 false-headed rules", lambda: run_consistency_check(graphs, LIMITS)
        )
        unsatisfiable = timed(
            "unsatisfiable classes: 3 rules",
            lambda: run_unsatisfiable_classes_check(graphs, LIMITS),
        )
        verdict = verdict_of(
            consistency,
            unsatisfiable,
            asserted=graphs.asserted_triple_count,
            closure=graphs.closure_triple_count,
        )
    return verdict, tuple(phases)


def run(case_id: str, mode: str) -> SideRun:
    case = build_case(case_id)
    before = peak_memory_mib()
    wall, cpu = time.perf_counter(), time.process_time()
    phases: tuple[PhaseSeconds, ...] = ()
    if mode == "phases":
        verdict, phases = _run_phases(case)
        detail = "by hand, step by step"
    else:
        verdict, detail = asyncio.run(_run_engine(case))
    wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
    peak = peak_memory_mib()
    return SideRun(
        case_id=case_id,
        side=f"dmw-{mode}",
        verdict=verdict,
        cost=Cost(wall_seconds=wall, cpu_seconds=cpu, peak_mib=peak, baseline_mib=before),
        phases=phases,
        detail=f"{detail}; {before:.1f} MiB peak before the run",
    )


def main(arguments: list[str]) -> int:
    case_id, mode = arguments
    sys.stdout.write(run(case_id, mode).model_dump_json() + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
