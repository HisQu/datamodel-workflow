"""The existing Linux packaged-install recipe as a scoped gate phase.

Its scope is levels.py's: decided in the Git checkout before the fleet snapshots it. The snapshot
runs the same recipe as a developer, building its own release in a clean container.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .common import RUN_LABEL, GateError, run, tool
from .runs import docker_lines, remove_run

if TYPE_CHECKING:
    from pathlib import Path

    from .phases import PhaseLog
    from .runs import GateRun

RECIPE = "test-connector-install-linux"


def check(snapshot: Path, phases: PhaseLog, gate_run: GateRun, *, selected: bool) -> None:
    """A failed install or tool result fails the gate; unrelated work has a named skip."""
    if not selected:
        print(f"SKIP {RECIPE}: no connector, packaging, pins or library-tool changes", flush=True)  # noqa: T201
        return
    docker = tool("docker")
    failure: BaseException | None = None
    try:
        with phases.phase(RECIPE) as phase:
            command = [tool("just"), f"stack_labels={gate_run.stack_labels}", RECIPE]
            run(command, snapshot, phase=phase)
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
