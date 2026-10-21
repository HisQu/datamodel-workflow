"""DMW's engine as the harness runs it: the runner of `dmw_runner.py` in a fresh process per
repeat, so that wall time, CPU time and peak memory belong to one run each."""

from __future__ import annotations

import statistics
import subprocess
import sys
from pathlib import Path
from typing import Final

from dmw_check_ab.results import Cost, SideRun

TOOL_DIRECTORY: Final = Path(__file__).resolve().parents[1]


def run_dmw(case_id: str, mode: str, repeats: int) -> SideRun:
    """`repeats` runs of the runner in `mode` (`engine` or `phases`), merged: the first
    run's answer, the median wall and CPU time, the highest peak memory."""
    runs = [_run_once(case_id, mode) for _ in range(repeats)]
    first = runs[0]
    cpu_times = [run.cost.cpu_seconds for run in runs if run.cost.cpu_seconds is not None]
    peaks = [run.cost.peak_mib for run in runs if run.cost.peak_mib is not None]
    walls = [run.cost.wall_seconds for run in runs]
    return first.model_copy(
        update={
            "cost": Cost(
                wall_seconds=statistics.median(walls),
                cpu_seconds=statistics.median(cpu_times) if cpu_times else None,
                peak_mib=max(peaks) if peaks else None,
                baseline_mib=first.cost.baseline_mib,
            ),
            "detail": f"{first.detail}; wall of each run {', '.join(f'{w:.3f}' for w in walls)} s",
        }
    )


def _run_once(case_id: str, mode: str) -> SideRun:
    completed = subprocess.run(
        [sys.executable, "-m", "dmw_check_ab.dmw_runner", case_id, mode],
        capture_output=True,
        text=True,
        check=False,
        cwd=TOOL_DIRECTORY,
    )
    if completed.returncode != 0:
        message = f"The DMW runner failed on {case_id} ({mode}): {completed.stderr[-600:]}"
        raise RuntimeError(message)
    return SideRun.model_validate_json(completed.stdout.strip().splitlines()[-1])
