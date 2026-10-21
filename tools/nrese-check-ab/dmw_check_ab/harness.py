"""One case through every arm: DMW's engine, NRESE's draft route, NRESE's repository routes.
Each NRESE arm gets a fresh container (so peak memory is that arm's alone); an arm that
fails is a result with its failure, never a gap."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw_check_ab.cases import Case, build_case, measured_case_ids
from dmw_check_ab.compare import Row, Truth, compare, truth
from dmw_check_ab.dmw_side import run_dmw
from dmw_check_ab.nrese_draft import inferred_baseline, run_draft
from dmw_check_ab.nrese_repository import run_repository
from dmw_check_ab.nrese_server import CONTAINER_PREFIX, NreseServer
from dmw_check_ab.results import Cost, Record, SideRun, Verdict

if TYPE_CHECKING:
    from collections.abc import Callable


class CaseResult(Record):
    case_id: str
    description: str
    dmw: SideRun
    dmw_phases: SideRun | None
    nrese_draft: SideRun
    nrese_repository: SideRun
    rows: tuple[Row, ...]
    truth: tuple[Truth, ...]


def failed_run(case_id: str, side: str, error: Exception) -> SideRun:
    return SideRun(
        case_id=case_id,
        side=side,
        verdict=Verdict(consistent=None, unsatisfiable_classes=(), complete=False),
        cost=Cost(wall_seconds=0.0),
        failure=f"{type(error).__name__}: {error}",
    )


def measure_baseline(image: str) -> int:
    with NreseServer(image, f"{CONTAINER_PREFIX}-baseline") as server:
        return inferred_baseline(server)


def run_case(case_id: str, image: str, repeats: int, baseline: int) -> CaseResult:
    case = build_case(case_id)
    dmw = run_dmw(case_id, "engine", repeats)
    phases = run_dmw(case_id, "phases", 1) if case_id in measured_case_ids() else None
    draft = _on_server(image, "draft", case, lambda server: run_draft(server, case, repeats))
    repository = _on_server(image, "repository", case, lambda server: run_repository(server, case))
    return CaseResult(
        case_id=case_id,
        description=case.description,
        dmw=dmw,
        dmw_phases=phases,
        nrese_draft=draft,
        nrese_repository=repository,
        rows=compare(dmw, draft, repository, inferred_baseline=baseline),
        truth=truth(case.fixture, dmw, draft, repository) if case.fixture is not None else (),
    )


def _on_server(image: str, arm: str, case: Case, run: Callable[[NreseServer], SideRun]) -> SideRun:
    try:
        with NreseServer(image, f"{CONTAINER_PREFIX}-{arm}") as server:
            return run(server)
    except Exception as error:  # noqa: BLE001 - an arm's failure is a result of the run
        return failed_run(case.case_id, f"nrese-{arm}", error)
