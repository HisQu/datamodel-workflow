# ruff: noqa: T201
"""`just sandbox` on this PC, and the jobs' steps on their fleet host.

just sandbox walk <walk.json>... [--commit REV] [--deadline MINUTES] [--results DIR] [--dry-run]
                 [--decides TEXT] [--on HOST]
    one fleet job per walk file; waits for them all, copies each job's results into
    .local/sandbox.results/<run>/<job id>/ beside the shared checkout, and prints each verdict;
    walks with `connectors` run on HOST, where the fleet account's Codex is signed in
just sandbox up --run NAME [--commit REV] [--seed NAME] [--for MINUTES] [--deadline MINUTES]
    a held stack for walkers and connectors on this PC (session.py); stays until `down`
just sandbox down --run NAME
scripts/sandbox.py job | job-held ...
    the jobs' steps on their host, as job.py builds them"""

from __future__ import annotations

import argparse
import io
import json
import secrets
import sys
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from gate_runner import avoided_hosts, fleet
from gate_runner.common import ROOT, GateError, capture, run, tool
from worktree_guards import Refused, worktree_root

from . import SandboxError, held, job, job_body, session
from .run_folder import Run, Session
from .seeds import SeedRecipe, recipe, rg_data_commit
from .walks import Walk, read_walk, walk_of

DEFAULT_DEADLINE_MINUTES = 120
RESULTS_FOLDER = "sandbox.results"
DEFAULT_SEED = "rg-texts"


def seed_recipe(text: str) -> SeedRecipe:
    try:
        return recipe(text)
    except SandboxError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def decision(text: str) -> str:
    if not text.strip():
        message = "--decides names what the walk decides"
        raise argparse.ArgumentTypeError(message)
    return text.strip()


def held_minutes(text: str) -> int:
    minutes = int(text)
    if not 1 <= minutes <= job.MOST_HELD_MINUTES:
        message = (
            f"a stack is held 1 to {job.MOST_HELD_MINUTES} minutes: with the {job.HELD_UP_MINUTES} "
            f"it may take to get up, a job's step runs {job.MOST_STEP_MINUTES} at most; split a "
            "longer round"
        )
        raise argparse.ArgumentTypeError(message)
    return minutes


def parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Disposable, seeded DMW stacks and headless walks as fleet jobs "
        "(scripts/sandbox_runner/README.md)."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    walk = commands.add_parser("walk", help="one fleet job per walk file; wait; collect results")
    walk.add_argument("walks", nargs="+", type=Path, metavar="WALK.json")
    walk.add_argument("--results", type=Path, help="where results go (default: a new run folder)")
    walk.add_argument("--dry-run", action="store_true", help="print the jobs, submit nothing")
    walk.add_argument(
        "--decides",
        type=decision,
        metavar="TEXT",
        help="the deploy that waits on this walk, for a pushed batch's: it ranks with merge gates",
    )
    walk.add_argument(
        "--on",
        metavar="HOST",
        help="for walks with `connectors`: the fleet host where the fleet account's Codex is "
        "signed in; the job is pinned there and checks the sign-in first",
    )
    up = commands.add_parser("up", help="a held stack for walkers and connectors on this PC")
    up.add_argument("--run", required=True, help="the run folder's name")
    up.add_argument(
        "--seed",
        type=seed_recipe,
        default=DEFAULT_SEED,
        help="a seed recipe (default %(default)s), staged:<module> or staged-over-api:<module>",
    )
    up.add_argument(
        "--for",
        dest="minutes",
        type=held_minutes,
        default=job.MOST_HELD_MINUTES,
        metavar="MINUTES",
        help=f"how long the stack is held, at most {job.MOST_HELD_MINUTES} (the default)",
    )
    up.add_argument(
        "--browser-checkout",
        type=Path,
        default=ROOT,
        help="a checkout whose frontend packages the walk helpers load (default: this one)",
    )
    up.add_argument(
        "--connector-build",
        type=Path,
        metavar="CHECKOUT",
        help="run the connector built from this checkout, not the published release",
    )
    up.add_argument(
        "--decides",
        type=decision,
        metavar="TEXT",
        help="the deploy that waits on the review held on this stack: it ranks as a deploy check",
    )
    for asking in (walk, up):
        asking.add_argument(
            "--commit",
            default="HEAD",
            help="the app the stacks run (default HEAD); the job runs this tool from HEAD",
        )
        asking.add_argument(
            "--deadline",
            type=int,
            default=DEFAULT_DEADLINE_MINUTES,
            metavar="MINUTES",
            help="how long to wait for the fleet, queue time included (default %(default)s)",
        )
    commands.add_parser("down").add_argument("--run", required=True)
    # The jobs' steps, as job.py builds them.
    step = commands.add_parser("job")
    step.add_argument("--walk", nargs=2, action="append", required=True, metavar=("NAME", "TEXT"))
    held_step = commands.add_parser("job-held")
    held_step.add_argument("--port", type=int, required=True)
    held_step.add_argument("--control-port", type=int, required=True)
    held_step.add_argument("--minutes", type=int, required=True, help="the hold, once it serves")
    for name in ("job", "job-held"):
        steps = commands.choices[name]
        steps.add_argument("--seed", required=True, type=seed_recipe)
        steps.add_argument("--app-commit", required=True)
        steps.add_argument("--tool-commit", required=True, help="the commit the job runs from")
        steps.add_argument("--deadline", type=int, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    options = parser().parse_args(argv)
    if options.command.startswith("job"):
        return job_step(options)
    try:
        match options.command:
            case "walk":
                return walk(options)
            case "up":
                return up(options)
            case _:
                return session.down(fleet_cli(), Run.named(options.run))
    except (SandboxError, GateError, Refused) as error:
        print(f"\nSANDBOX FAILED: {error}", file=sys.stderr)
        return 1


def job_step(options: argparse.Namespace) -> int:
    """A job's step on its fleet host; all it prints goes into the job's results too."""
    seed: SeedRecipe = options.seed
    with fleet.logged_to_job_results():
        if options.command == "job":
            walks = tuple(walk_of(name, text) for name, text in options.walk)
            walk_job = job_body.WalkJob(walks, seed, options.app_commit, options.tool_commit)
            return job_body.run_walk_job(walk_job, options.deadline)
        held_job = held.HeldJob(
            recipe=seed,
            app_commit=options.app_commit,
            tool_commit=options.tool_commit,
            port=options.port,
            control_port=options.control_port,
            minutes=options.minutes,
        )
        return held.run_held(held_job, options.deadline)


def fleet_cli() -> str:
    if (cli := fleet.fleet_cli()) is None:
        message = f"no fleet CLI ({fleet.CLI_VARIABLE}, or `fleet` on PATH)"
        raise SandboxError(message)
    return cli


def sources(app_revision: str, seed: SeedRecipe) -> job.Sources:
    """The job's code and data: this tool at HEAD, the app at its revision, RG_data if seeded."""
    app_commit = resolved(app_revision)
    rg_data = rg_data_input(seed, app_commit)
    return job.Sources(ROOT, resolved("HEAD"), app_commit, rg_data)


def up(options: argparse.Namespace) -> int:
    held_session = Session(
        run=Run.named(options.run),
        seed=options.seed.name,
        sources=sources(options.commit, options.seed),
        minutes=options.minutes,
        connector_version=session.current_release(),
        browser_checkout=options.browser_checkout.resolve(),
        decides=options.decides,
        connector_build=options.connector_build and options.connector_build.resolve(),
    )
    return session.up(fleet_cli(), held_session, options.deadline)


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
    walks = [read_walk(path) for path in options.walks]
    names = [walk.name for walk in walks]
    if len(set(names)) != len(names):
        message = "two walk files have the same name; each names its job and results"
        raise SandboxError(message)
    # One job per seed: one stack and one seed restore for all its walks, run in the given order.
    batches: dict[str, list[Walk]] = {}
    for each in walks:
        batches.setdefault(each.seed, []).append(each)
    jobs = [
        job.spec(batch, sources(options.commit, recipe(seed)), options.decides, options.on)
        for seed, batch in batches.items()
    ]
    cli = fleet_cli()
    if options.dry_run:
        # Each job as fleet.submit sends it, kept off the hosts DMW avoids by a `fleet check`.
        for spec in jobs:
            kept = avoided_hosts.avoiding(partial(fleet.call, cli), [spec], fleet.job_text(spec))
            if kept is None:
                message = (
                    "the fleet's coordinator can't be reached, so no `fleet check` names hosts"
                )
                raise SandboxError(message)
            print(fleet.job_text(kept[0]))
        return 0
    results = options.results or run_folder()
    # The gate's job set: submitted together, waited for side by side, cancelled together on an
    # interrupt or once one of them fails.
    job_set = fleet.JobSet(cli)
    if job_set.submit(jobs) is None:
        message = "the fleet's coordinator can't be reached; nothing runs here instead"
        raise SandboxError(message)
    for spec in jobs:
        job_id = spec["id"]
        print(f"Submitted {job_id} ({spec['kind']}); `fleet why {job_id}` says what it waits for.")
    print(f"Each job's results go into {results} as it ends.")
    verdicts: list[Verdict] = []
    try:
        job_set.wait_all(time.monotonic() + options.deadline * 60)
    finally:
        # The jobs that ended keep their results whatever ended the wait (a deadline, a failure,
        # an interrupt), and the wait's own failure goes on after them.
        verdicts = [collected(cli, job, answer, results) for job, answer in job_set.ended.items()]
        print("\nVerdicts:")
        for verdict in verdicts:
            print(
                f"  {verdict.job_id}: {verdict.state}, {verdict.outcome} ({verdict.results.name})"
            )
    return 0 if len(verdicts) == len(job_set.ids) and all(v.passed for v in verdicts) else 1


def collected(cli: str, job_id: str, ended: dict[str, str], results: Path) -> Verdict:
    """An ended job's results copied here, and its summary read. A cancelled job has none, so
    the run's folder is made only once a job brings some."""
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


def rg_data_input(seed: SeedRecipe, commit: str) -> tuple[Path, str] | None:
    """The RG_data repository on this PC (the justfile's `rg_data`, RG_DATA_DIRECTORY) and the
    commit the seed's descriptor names at `commit`, when the seed has RG."""
    if seed.rg_source is None:
        return None
    git = tool("git")
    descriptor = run([git, "show", f"{commit}:{seed.rg_source}"], ROOT, quiet=True)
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
