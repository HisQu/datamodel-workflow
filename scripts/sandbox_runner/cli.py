# ruff: noqa: T201
"""`just sandbox` on this PC, and the job's step on its fleet host.

just sandbox walk <walk.json>... [--commit REV] [--deadline MINUTES] [--results DIR] [--dry-run]
    one fleet job per walk file; waits for them all, copies each job's results into
    .local/sandbox.results/<run>/<job id>/ beside the shared checkout, and prints each verdict
scripts/sandbox.py job ...
    the job's step on its host, as job.py builds it"""

from __future__ import annotations

import argparse
import io
import json
import secrets
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from gate_runner import fleet
from gate_runner.common import ROOT, GateError, capture, run
from worktree_guards import Refused, worktree_root

from . import SandboxError, job, job_body
from .seeds import RECIPES, SeedRecipe, rg_data_commit
from .stack import tool
from .walks import read_walk

DEFAULT_DEADLINE_MINUTES = 120
RESULTS_FOLDER = "sandbox.results"


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Disposable, seeded DMW stacks and headless walks as fleet jobs "
        "(scripts/sandbox_runner/README.md)."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    walk = commands.add_parser("walk", help="one fleet job per walk file; wait; collect results")
    walk.add_argument("walks", nargs="+", type=Path, metavar="WALK.json")
    walk.add_argument(
        "--commit",
        default="HEAD",
        help="the app the stacks run (default HEAD); the job runs this tool from HEAD",
    )
    walk.add_argument(
        "--deadline",
        type=int,
        default=DEFAULT_DEADLINE_MINUTES,
        metavar="MINUTES",
        help="how long to wait for all jobs, queue time included (default %(default)s)",
    )
    walk.add_argument("--results", type=Path, help="where results go (default: a new run folder)")
    walk.add_argument("--dry-run", action="store_true", help="print the jobs, submit nothing")
    # The job's step, as job.py builds it.
    step = commands.add_parser("job")
    step.add_argument("--walk-name", required=True)
    step.add_argument("--walk", required=True)
    step.add_argument("--seed", required=True, choices=RECIPES)
    step.add_argument("--app-commit", required=True)
    step.add_argument("--deadline", type=int, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    options = parser().parse_args(argv)
    if options.command == "job":
        recipe = RECIPES[options.seed]
        walk_job = job_body.WalkJob(options.walk_name, options.walk, recipe, options.app_commit)
        with fleet.logged_to_job_results():
            return job_body.run_job(walk_job, options.deadline)
    try:
        return walk(options)
    except (SandboxError, GateError, Refused) as error:
        print(f"\nSANDBOX FAILED: {error}", file=sys.stderr)
        return 1


@dataclass(frozen=True, slots=True)
class Verdict:
    job_id: str
    state: str
    outcome: str
    results: Path

    @property
    def passed(self) -> bool:
        return self.state == "done" and self.outcome == "passed"


def walk(options: argparse.Namespace) -> int:
    walks = [read_walk(path, RECIPES) for path in options.walks]
    names = [walk.name for walk in walks]
    if len(set(names)) != len(names):
        message = "two walk files have the same name; each names its job and results"
        raise SandboxError(message)
    commits = (resolved("HEAD"), resolved(options.commit))
    jobs = [
        job.spec(walk, commits, ROOT, rg_data_input(RECIPES[walk.seed], commits[1]))
        for walk in walks
    ]
    if options.dry_run:
        for spec in jobs:
            print(fleet.job_text(spec))
        return 0
    cli = fleet.fleet_cli()
    if cli is None:
        message = f"no fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH)"
        raise SandboxError(message)
    results = options.results or run_folder()
    submitted: list[str] = []
    try:
        for spec in jobs:
            if (job_id := fleet.submit(cli, spec)) is None:
                message = "the fleet's coordinator can't be reached; nothing runs here instead"
                raise SandboxError(message)
            submitted.append(job_id)
            print(f"Submitted {job_id} ({job.KIND}); `fleet why {job_id}` says what it waits for.")
        print(f"Each job's results go into {results} as it ends.")
        deadline = time.monotonic() + options.deadline * 60
        verdicts = [collected(cli, job_id, deadline, results) for job_id in submitted]
    except KeyboardInterrupt:
        for job_id in submitted:
            capture([cli, "cancel", job_id])
        raise
    print("\nVerdicts:")
    for verdict in verdicts:
        print(f"  {verdict.job_id}: {verdict.state}, {verdict.outcome} ({verdict.results.name})")
    return 0 if all(verdict.passed for verdict in verdicts) else 1


def collected(cli: str, job_id: str, deadline: float, results: Path) -> Verdict:
    """Wait for the job, copy its results here, and read its summary. A cancelled job has none,
    so the run's folder is made only once a job brings some."""
    ended = fleet.wait(cli, job_id, deadline)
    folder = results / job_id
    if ended["state"] == "cancelled":
        return Verdict(job_id, ended["state"], "cancelled", folder)
    made(results)
    copied = capture([cli, "results", job_id, "--to", str(results)])
    summary = folder / job_body.SUMMARY_FILE
    if copied.returncode != 0 or not summary.is_file():
        reason = copied.stderr.strip() or "it wrote no summary"
        return Verdict(job_id, ended["state"], f"no results ({reason})", folder)
    outcome = json.loads(summary.read_text(encoding="utf-8")).get("outcome", "no outcome")
    return Verdict(job_id, ended["state"], str(outcome), folder)


def resolved(revision: str) -> str:
    return run([tool("git"), "rev-parse", f"{revision}^{{commit}}"], ROOT, quiet=True).strip()


def rg_data_input(recipe: SeedRecipe, commit: str) -> tuple[Path, str] | None:
    """The RG_data repository on this PC (the justfile's `rg_data`, RG_DATA_DIRECTORY) and the
    commit the seed's descriptor names at `commit`, when the recipe seeds RG."""
    if recipe.rg_source is None:
        return None
    git = tool("git")
    descriptor = run([git, "show", f"{commit}:{recipe.rg_source}"], ROOT, quiet=True)
    rg_commit = rg_data_commit(descriptor)
    repository = Path(run([tool("just"), "--evaluate", "rg_data"], ROOT, quiet=True).strip())
    found = capture([git, "-C", str(repository), "cat-file", "-e", f"{rg_commit}^{{commit}}"])
    if found.returncode != 0:
        message = (
            f"RG_data at {repository} lacks {rg_commit[:9]}: fetch it there, or name a clone "
            "that has it with RG_DATA_DIRECTORY"
        )
        raise SandboxError(message)
    return repository, rg_commit


def run_folder() -> Path:
    """A new run's folder in the workspace's .local, beside the shared checkout."""
    run_name = f"{time.strftime('%Y%m%d-%H%M')}-{secrets.token_hex(2)}"
    return worktree_root(ROOT).parent / RESULTS_FOLDER / run_name


def made(folder: Path) -> None:
    """The results folder, with its owner note, the first time a job brings results."""
    if folder.is_dir():
        return
    folder.mkdir(parents=True)
    (folder / "OWNER.txt").write_text(
        "Results of one `just sandbox walk` run (scripts/sandbox_runner/README.md): fictional "
        "data only. Kept as evidence; its owner removes it once the report citing it is "
        "accepted.\n",
        encoding="utf-8",
    )
