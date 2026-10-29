"""The existing Linux packaged-install recipe as a scoped gate phase.

Scope is decided in the Git checkout before the fleet snapshots it. The snapshot
runs the same recipe as a developer, building its own release in a clean container.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .common import ROOT, RUN_LABEL, GateError, capture, run, tool
from .runs import docker_lines, remove_run

if TYPE_CHECKING:
    from pathlib import Path

    from .phases import PhaseLog
    from .runs import GateRun

RECIPE = "test-connector-install-linux"
PREFIXES = ("connector/", "tools/", "server/seed/", "scripts/gate_runner/", "scripts/tool_wheels.")
FILES = {"versions.toml", "justfile", ".github/workflows/connector-release.yml"}


def touches_package(paths: list[str]) -> bool:
    """Packaging, pinned runtimes, and the library tools they execute share this check."""
    return any(path in FILES or path.startswith(PREFIXES) for path in paths)


def needed() -> bool:
    """Compare all branch work with integration; at integration HEAD, check its last merge.

    With no integration ref or parent, fail closed and run the installed check.
    """
    git = tool("git")
    base = capture([git, "merge-base", "origin/v2", "HEAD"], cwd=ROOT)
    head = capture([git, "rev-parse", "HEAD"], cwd=ROOT)
    if base.returncode or head.returncode:
        return True
    revision = base.stdout.strip()
    if revision == head.stdout.strip():
        revision = "HEAD^"
    diff = capture([git, "diff", "--name-only", revision, "HEAD"], cwd=ROOT)
    return diff.returncode != 0 or touches_package(diff.stdout.splitlines())


def check(snapshot: Path, phases: PhaseLog, gate_run: GateRun, *, selected: bool) -> None:
    """A failed install or tool result fails the gate; unrelated work has a named skip."""
    if not selected:
        print(f"SKIP {RECIPE}: no connector, packaging, pins or library-tool changes", flush=True)  # noqa: T201
        return
    docker = tool("docker")
    labels = " ".join(f"{key}={value}" for key, value in gate_run.labels.items())
    failure: BaseException | None = None
    try:
        with phases.phase(RECIPE) as phase:
            run([tool("just"), f"stack_labels={labels}", RECIPE], snapshot, phase=phase)
    except BaseException as error:
        failure = error
        raise
    finally:
        errors = remove_run(docker, gate_run.run_id)
        # This recipe also builds disposable images. The general gate cleaner owns
        # containers, volumes and networks; remove only this stage's labelled images.
        try:
            images = docker_lines(
                docker,
                "image",
                "ls",
                "--filter",
                f"label={RUN_LABEL}={gate_run.run_id}",
                "--format",
                "{{.ID}}",
            )
            if images:
                docker_lines(docker, "image", "rm", *dict.fromkeys(images))
        except GateError as error:
            errors.append(str(error))
        if errors:
            message = "cleanup failed: " + "; ".join(errors)
            if failure is not None:
                message = f"{failure}; {message}"
            raise GateError(message) from failure
