"""`python -m dmw_check_ab --image IMAGE --out DIRECTORY [--case ID ...] [--repeats N]`.

Runs the cases through DMW's engine and NRESE (draft route and repository routes), and
writes `results.json` and `results.md` to the output directory. The NRESE image is built
from the NRESE checkout beforehand (README.md). The harness starts and removes only
containers whose names begin with `dmw-h27-nrese`.
"""

from __future__ import annotations

import argparse
import platform
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dmw_check_ab.cases import case_ids
from dmw_check_ab.harness import CaseResult, measure_baseline, run_case
from dmw_check_ab.report import render

if TYPE_CHECKING:
    from collections.abc import Sequence


def _conditions(image: str, repeats: int, baseline: int) -> list[str]:
    image_id = subprocess.run(  # noqa: S603 - docker CLI, the image name is the caller's
        ["docker", "image", "inspect", "--format", "{{.Id}}", image],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return [
        f"Host: {platform.platform()}, {platform.processor() or 'unknown CPU'}; "
        f"Python {platform.python_version()}.",
        f"NRESE image `{image}` ({image_id[:19]}), one fresh container per case and arm, "
        "memory limit 6 GiB, CPUs not limited, store mode in-memory, reasoning mode owl2-rl.",
        f"Repeats per case: {repeats} (DMW: one process per run; NRESE draft: calls on one server, "
        "the first cold). The repository arm runs once, cold.",
        f"NRESE's axiomatic inferred triples on an empty graph: {baseline} (subtracted from its "
        "inferred counts).",
        "Other work ran on the machine at the same time; times are for comparison within this "
        "run, not benchmarks.",
    ]


def main(arguments: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="dmw_check_ab")
    parser.add_argument("--image", required=True, help="the NRESE server image")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--case", action="append", dest="cases", help="a case ID; default all")
    parser.add_argument("--repeats", type=int, default=3)
    options = parser.parse_args(arguments)
    options.out.mkdir(parents=True, exist_ok=True)
    baseline = measure_baseline(options.image)
    results: list[CaseResult] = []
    for case_id in options.cases or case_ids():
        sys.stderr.write(f"{case_id} ...\n")
        results.append(run_case(case_id, options.image, options.repeats, baseline))
    (options.out / "results.json").write_text(
        "[" + ",\n".join(result.model_dump_json(indent=1) for result in results) + "]\n",
        encoding="utf-8",
    )
    (options.out / "results.md").write_text(
        render(results, _conditions(options.image, options.repeats, baseline)), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
