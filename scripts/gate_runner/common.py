# ruff: noqa: S101
"""Shared gate settings and command execution."""

from __future__ import annotations

import codecs
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final, TextIO

from process_tree import ProcessTree

if TYPE_CHECKING:
    from .phases import Phase

ROOT: Final = Path(__file__).resolve().parents[2]
LOCAL_FOLDER: Final = Path(".local")
TRACKED_FILES: Final = ".gate-tracked-files"
OWNER_LABEL: Final = "dmw.owner=gate"
RUN_LABEL: Final = "dmw.gate-run"
STARTED_LABEL: Final = "dmw.gate-started"
# `just check` without the server tests: the gate runs those once, against the databases.
CHECK_RECIPE: Final = "_static-checks"
# P-I: the main pages headless on a fictional world, with its own disposable MongoDB and the
# pinned browser (`just check-browser`); a phase after the server tests, not beside them.
VISIBLE_IDS_RECIPE: Final = "check-visible-ids"
# The Run log follows its end only while the reader is there (#204): the real log in the same
# pinned browser, no app and no database; a phase of the visible-ids lane, the one with a browser.
RUN_FOLLOW_RECIPE: Final = "check-run-follow"
# NRESE from the pinned OWL-RS commit, on a host whose Docker lacks its image.
NRESE_BUILD_RECIPE: Final = "nrese-build"
# The files the justfile reads as it loads, from the repository root: a justfile evaluated outside
# a checkout needs them beside it, at the same commit.
JUSTFILE_READS: Final = ("versions.toml", "scripts/tool_wheels.toml")
# A container as a fleet job declares it (the fleet's F61): its name, memory in GiB and CPUs.
type Container = dict[str, str | float]
# The exchange stack's services and the limits of each; the MongoDB stack's are its profile's
# (scripts/mongo_search.py). Read through their restarts, QLever peaked at 0.02 GB and NRESE at 0.03
# (dmw-gate-exchange-24d474c0-fe709195, 28 Dec 2026).
EXCHANGE_SERVICES: Final = ("qlever", "nrese")
MEMORY_LIMIT: Final = "1g"
CPU_LIMIT: Final = "1"
# The container that holds NRESE's image and gives its binary (nrese_artefact.held); it never
# starts, but the fleet counts it.
NRESE_COPY: Final[Container] = {"name": "nrese-copy", "memory_gb": 0.125, "cpus": 0.1}


def limit_arguments(container: Container) -> list[str]:
    """`docker run`'s limits for a container, exactly as it is declared."""
    memory = round(float(container["memory_gb"]) * 1024)
    return [f"--memory={memory}m", f"--cpus={container['cpus']}"]


READY_TIMEOUT_SECONDS: Final = 240
# No server test runs longer: past it, pytest dumps every thread's traceback and ends that
# worker, so a hang fails with evidence instead of holding the gate (a fleet proof on gamergrill
# sat 80 minutes on one test, 29 Oct 2026). About twice the longest measured test on a quiet
# host: the RG-like project's library upgrade (tests/api/test_dmw_library_upgrade_projects.py),
# 629 s on phuoc-yu and 778 s on office-pc at origin/v2 948e9b68e, and past the earlier 900 s on
# khaleesi-wsl and on a loaded office-pc (13 Dec 2026, dmw-gate-focused-948e9b68-a8aa356f,
# dmw-gate-server-library-e744a9c2-7919230d).
TEST_TIMEOUT_SECONDS: Final = 1500
# How a hang ends in every pytest the gate starts. A worker the timeout ends is not replaced:
# pytest-xdist 3.8.0 hands its replacement the scopes the ended worker had finished, sends it
# an empty run and then waits for ever, so a timeout held a lane to its fleet deadline with no
# summary (dmw-gate-server-library-e744a9c2-7919230d, 13 Dec 2026). The session ends as failed,
# with the outcomes it has.
HANG_GUARD: Final = (
    f"--override-ini=faulthandler_timeout={TEST_TIMEOUT_SECONDS}",
    "--override-ini=faulthandler_exit_on_timeout=true",
    "--max-worker-restart=0",
)
# Explicit opt-in exclusions: what runs by name only, or needs a stack this gate does not start.
OPT_IN_EXCLUSIONS: Final = {
    "tests/data/knowledge/test_real_researchspace.py": "requires the owned ResearchSpace stack",
    "tests/api/routes/test_companion_sign_in_live.py": "requires the owned Hydra sign-in stack",
    "tests/mvp3/test_round_trip.py": "requires the stack `just rs-up` starts (MVP 3 round trip)",
    "tests/api/test_process_ontology_stage_rebuild.py": "rebuilds a stored state, by name only",
}
EXCHANGE_TEST: Final = "tests/data/knowledge/test_real_exchange.py"
NRESE_TESTS: Final = "tests/data/nrese"
"""NRESE's contract tests and the NRESE engine's known-gap test (ADR-0049): against the exchange
stack's NRESE, so they run whenever the pin moves (#303)."""
EXCHANGE_TESTS: Final = (EXCHANGE_TEST, NRESE_TESTS)
"""What only the exchange lane runs, beside its stack; a skip there fails the lane."""
OUTCOME_REPORT: Final = ".gate-outcomes.xml"
# Each test of the last server-test run with its outcome, one a line (outcomes.py).
TEST_OUTCOMES: Final = ".gate-test-outcomes"
# What a check leaves for a person to apply (a patch, a list), under the checkout it ran in; a
# gate copies it into its results as CHECK_OUTPUTS_RESULT, so a fleet job's results carry it.
CHECK_OUTPUTS: Final = Path(".local/check-out")
CHECK_OUTPUTS_RESULT: Final = "check-out"
# The fleet CLI's exit status when it can't reach the coordinator; during `wait`, "wait again".
COORDINATOR_UNREACHABLE: Final = 4
UTF8_DECODER: Final = codecs.getincrementaldecoder("utf-8")
PIPE_CHUNK_BYTES: Final = 65536


class GateError(Exception):
    """The gate failed, or could not run."""


def run(  # noqa: PLR0913 - the one way the gate runs a command
    argv: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    *,
    quiet: bool = False,
    output: TextIO | None = None,
    phase: Phase | None = None,
) -> str:
    """Run a command, echo its output as it comes (to `output`, else stdout), return it;
    GateError on a non-zero exit. The CPU seconds of the command and all it starts count
    for `phase`, which can stop them while they run."""
    stream = sys.stdout if output is None else output
    if not quiet:
        print(f"\n$ {' '.join(argv)}", file=stream, flush=True)
    tree = ProcessTree(argv, cwd, env)
    if phase is not None:
        phase.attach(tree)
    stdout = tree.process.stdout
    assert stdout is not None
    # Echo what arrives, not whole lines: a line of test dots can take minutes to fill.
    decoder = io.IncrementalNewlineDecoder(UTF8_DECODER(errors="replace"), translate=True)
    parts: list[str] = []
    try:
        while chunk := os.read(stdout.fileno(), PIPE_CHUNK_BYTES):
            parts.append(text := decoder.decode(chunk))
            if not quiet:
                print(text, end="", file=stream, flush=True)
        parts.append(decoder.decode(b"", final=True))
        code = tree.wait()
    except BaseException:
        # Interrupted: nothing it started may outlive the gate.
        tree.stop()
        raise
    finally:
        stdout.close()
        if phase is not None:
            phase.ended(tree)
    if code != 0:
        message = f"`{' '.join(argv)}` failed (exit {code})."
        raise GateError(message)
    return "".join(parts)


def capture(
    argv: list[str], *, cwd: Path | None = None, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a command quietly and return its outcome, whatever its exit code."""
    return subprocess.run(  # noqa: S603 - argv built here, no shell
        argv,
        cwd=cwd,
        # A fleet step on Windows has no valid stdin handle; the gate reads nothing from it.
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def snapshot_slot(number: int) -> str:
    """The folder name of snapshot slot `number`: `gate` for a lone gate, `gate-2` and on for
    gates beside it."""
    return "gate" if number == 1 else f"gate-{number}"


def tool(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        message = f"{name} is not installed; the gate needs git, just, uv, node and docker."
        raise GateError(message)
    return found


def git_show(repository: Path, commit: str, name: str) -> str:
    return run([tool("git"), "show", f"{commit}:{name}"], repository, quiet=True)


def nrese_image_tag(commit: str) -> str:
    """The NRESE image tag, as the justfile at `commit` derives it from the OWL-RS commit: that
    justfile and the files it reads (JUSTFILE_READS), evaluated in a temporary folder."""
    with tempfile.TemporaryDirectory(prefix="dmw-gate-justfile-") as folder:
        for name in ("justfile", *JUSTFILE_READS):
            (Path(folder) / name).parent.mkdir(parents=True, exist_ok=True)
            (Path(folder) / name).write_text(git_show(ROOT, commit, name), encoding="utf-8")
        justfile = str(Path(folder) / "justfile")
        argv = [tool("just"), "--justfile", justfile, "--working-directory", str(ROOT)]
        return run([*argv, "--evaluate", "nrese_image"], ROOT, quiet=True).strip()


def commit_environment(repository: Path, *parents: str) -> dict[str, str]:
    """The environment for a commit the gate makes itself (the merge it gates, a proof): the
    first commit's committer as author and committer, dated at the latest commit time of
    `parents`, so the same parents make the same commit on every run, whatever the clock or the
    environment says; a rerun then asks the fleet the same question (fleet_set.py)."""
    git = tool("git")
    who = run([git, "show", "-s", "--format=%cn%n%ce", parents[0]], repository, quiet=True)
    name, email = who.splitlines()
    times = run([git, "show", "-s", "--format=%ct", *parents], repository, quiet=True).split()
    fixed = {"NAME": name, "EMAIL": email, "DATE": f"@{max(int(each) for each in times)} +0000"}
    roles = ("AUTHOR", "COMMITTER")
    return {**os.environ, **{f"GIT_{r}_{k}": v for r in roles for k, v in fixed.items()}}


def default_workers() -> int:
    """Half the CPUs this process may use: the rest serve MongoDB and whoever else is here."""
    return max(1, (os.process_cpu_count() or 2) // 2)


def head(*, short: bool) -> str:
    argv = [tool("git"), "rev-parse", *(["--short"] if short else []), "HEAD"]
    return run(argv, ROOT, quiet=True).strip()
