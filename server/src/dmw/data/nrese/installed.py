"""NRESE's build in the server image (server/Dockerfile, ADR-0049 decision 4), as the deploy's
check asks inside the built image (scripts/deploy_setup.py, beside GTA's).

`just deploy-archive` ships the build of the pin, checked against the commit's versions.toml,
with build.json naming that pin; the image installs it at `INSTALL_DIRECTORY` once its SHA-256
holds. Here the binary answers `--version` alone. NRESE checks its CPU before anything else, so a
host below the CPU level the build is made for gets NRESE's own refusal, never an illegal
instruction at the first run; a build that names another revision than its build.json's pin is
not the one archived."""

from __future__ import annotations

import signal
import subprocess
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

INSTALL_DIRECTORY: Final = Path("/opt/nrese")
VERSION_SECONDS: Final = 10.0
"""`--version` starts nothing and answers in milliseconds; past this the binary does not run."""
_CPU_REFUSAL: Final = "built for a CPU with"
"""NRESE's own words when this CPU lacks what the build uses (nrese_store::cpu)."""


class _Build(BaseModel):
    model_config = ConfigDict(extra="ignore")
    commit: str
    cpu: str


def installed_nrese_problems(installed: Path = INSTALL_DIRECTORY) -> list[str]:
    """What keeps the image's NRESE from running here, each as an operator reads it at a deploy;
    none when it runs and is the build of its pin."""
    binary, build_file = installed / "nrese-server", installed / "build.json"
    try:
        build = _Build.model_validate_json(build_file.read_bytes())
    except (OSError, ValidationError):
        build = None
    if build is None or not binary.is_file():
        return ["the image carries no NRESE at the server's pin (just deploy-archive adds it)"]
    try:
        done = subprocess.run(  # noqa: S603 - the image's own binary, one fixed argument
            [str(binary), "--version"],
            capture_output=True,
            text=True,
            timeout=VERSION_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return [f"the image's NRESE does not run here ({type(error).__name__}: {error})"]
    said = (done.stderr or done.stdout).strip()
    # NRESE's own refusal, or an illegal instruction before it could print one.
    if done.returncode == -signal.SIGILL or (done.returncode != 0 and _CPU_REFUSAL in said):
        return [
            f"this host's CPU lacks {build.cpu}, which the image's NRESE is built for, so it "
            f"cannot run here; deploy on a host whose CPU has it. NRESE says: {said or 'nothing'}"
        ]
    if done.returncode != 0:
        return [f"the image's NRESE does not run here: {said}"]
    if done.stdout.split()[-1:] != [build.commit]:
        return [
            f"the image's NRESE names itself {done.stdout.strip()!r}, not the pin it was "
            f"archived for ({build.commit}): build it again (just nrese-artefact), then pack the "
            "archive again (just deploy-archive)"
        ]
    return []
