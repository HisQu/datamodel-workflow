"""The run's results as Markdown tables, ready to paste into the research note."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw_check_ab.compare import Outcome

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw_check_ab.harness import CaseResult
    from dmw_check_ab.results import SideRun


def render(results: Sequence[CaseResult], conditions: Sequence[str]) -> str:
    sections = [
        "## Measurement conditions\n\n" + "\n".join(f"- {line}" for line in conditions),
        "## Answers per case\n\n" + _answers(results),
        "## Differences\n\n" + _differences(results),
        "## Against the known answer (fictional fixtures)\n\n" + _truth(results),
        "## Cost on the real inputs\n\n" + _costs(results),
        "## Where the time goes\n\n" + _phases(results),
        "## Failures\n\n" + _failures(results),
    ]
    return "\n\n".join(sections) + "\n"


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    if not rows:
        return "None."
    lines = [
        "| " + " | ".join(header) + " |",
        "|" + "|".join("---" for _ in header) + "|",
        *("| " + " | ".join(row) + " |" for row in rows),
    ]
    return "\n".join(lines)


def _answer(run: SideRun) -> str:
    if run.failure is not None:
        return f"failed: {run.failure[:80]}"
    verdict = run.verdict
    state = {None: "undecided", True: "consistent", False: "inconsistent"}[verdict.consistent]
    return f"{state}; {len(verdict.unsatisfiable_classes)} unsat" + (
        "" if verdict.complete else "; incomplete"
    )


def _answers(results: Sequence[CaseResult]) -> str:
    return _table(
        (
            "Case",
            "Asserted",
            "DMW",
            "NRESE draft (RL verdict, DL classes)",
            "NRESE repository (DL)",
        ),
        [
            (
                f"`{result.case_id}`",
                str(result.dmw.verdict.asserted_triples),
                _answer(result.dmw),
                _answer(result.nrese_draft),
                _answer(result.nrese_repository),
            )
            for result in results
        ],
    )


def _differences(results: Sequence[CaseResult]) -> str:
    rows = [
        (f"`{result.case_id}`", row.topic, row.dmw, row.nrese, row.outcome.value, row.note)
        for result in results
        for row in result.rows
        if row.outcome is not Outcome.SAME
    ]
    same = sum(row.outcome is Outcome.SAME for result in results for row in result.rows)
    table = _table(("Case", "Topic", "DMW", "NRESE", "Outcome", "Note"), rows)
    return f"{same} comparisons agree. The others:\n\n{table}"


def _truth(results: Sequence[CaseResult]) -> str:
    return _table(
        ("Fixture", "Topic", "Known answer", "DMW", "NRESE draft", "NRESE repository"),
        [
            (
                f"`{result.case_id}`",
                row.topic,
                row.expected,
                row.dmw,
                row.nrese_draft,
                row.nrese_repository,
            )
            for result in results
            for row in result.truth
        ],
    )


def _cost_row(
    case_id: str, label: str, run: SideRun, *, extra_seconds: float = 0.0
) -> tuple[str, ...]:
    cost = run.cost
    if run.failure is not None:
        return (f"`{case_id}`", label, "failed", "", "", "")
    cpu = "" if cost.cpu_seconds is None else f"{cost.cpu_seconds:.3f}"
    peak = "" if cost.peak_mib is None else f"{cost.peak_mib:.0f}"
    added = (
        ""
        if cost.peak_mib is None or cost.baseline_mib is None
        else f"{cost.peak_mib - cost.baseline_mib:.0f}"
    )
    return (f"`{case_id}`", label, f"{cost.wall_seconds + extra_seconds:.3f}", cpu, peak, added)


def _conversion_seconds(run: SideRun) -> float:
    return sum(phase.seconds for phase in run.phases if phase.name.startswith("client:"))


def _costs(results: Sequence[CaseResult]) -> str:
    return _table(
        ("Case", "Side", "Wall s (median)", "CPU s", "Peak MiB", "Peak less baseline MiB"),
        [
            row
            for result in results
            if result.dmw_phases is not None
            for row in (
                _cost_row(result.case_id, "DMW engine (own process)", result.dmw),
                _cost_row(result.case_id, "NRESE draft call", result.nrese_draft),
                _cost_row(
                    result.case_id,
                    "NRESE draft call + Turtle to N-Triples",
                    result.nrese_draft,
                    extra_seconds=_conversion_seconds(result.nrese_draft),
                ),
                _cost_row(
                    result.case_id, "NRESE repository (load + classify)", result.nrese_repository
                ),
            )
        ],
    )


def _phases(results: Sequence[CaseResult]) -> str:
    rows = [
        (f"`{result.case_id}`", label, phase.name, f"{phase.seconds:.4f}")
        for result in results
        if result.dmw_phases is not None
        for label, run in (
            ("DMW", result.dmw_phases),
            ("NRESE draft", result.nrese_draft),
            ("NRESE repository", result.nrese_repository),
        )
        for phase in run.phases
    ]
    return _table(("Case", "Side", "Phase", "Seconds"), rows)


def _failures(results: Sequence[CaseResult]) -> str:
    rows = [
        (f"`{result.case_id}`", run.side, run.failure)
        for result in results
        for run in (result.dmw, result.nrese_draft, result.nrese_repository)
        if run.failure is not None
    ]
    return _table(("Case", "Side", "Failure"), rows)
