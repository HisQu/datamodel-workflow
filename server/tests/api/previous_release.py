"""The release an installation runs before this one, started as itself: its `server/` tree, read
from the Git object of `PREVIOUS_RELEASE`, runs in a child process with this environment's
Python, on a test's own settings file and database. So a test can install the library that
release shipped, with that release's code, and then start this release over the same store, as
a deploy does (docs/deploy.md D-12). Fictional data only.

It reads the commit from the repository `DMW_TEST_REPOSITORY` names: the gate's checkout, as
its snapshot is no Git work tree (scripts/gate_runner/containers.py). A fleet job's checkout
carries every commit its own reaches (checkout_commit.py), and the previous release is an
ancestor of every later one. Elsewhere it reads this checkout's. When the dependencies of the
two releases differ, the child fails to start, and says so."""

from __future__ import annotations

import io
import os
import subprocess
import sys
import tarfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Final

import httpx2

from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE

if TYPE_CHECKING:
    from collections.abc import Iterator

PREVIOUS_RELEASE: Final = "1f40f14289f7baf32e60211dc9578a8034f72550"
"""The release live runs (deployed 10 Dec 2026): each deploy moves this to the release it
installs, so the next candidate is tested against what live will run before it."""
REPOSITORY_VARIABLE: Final = "DMW_TEST_REPOSITORY"
_THIS_CHECKOUT: Final = Path(__file__).resolve().parents[3]
_STARTED_WITHIN_SECONDS: Final = 180.0
_STOPPED_WITHIN_SECONDS: Final = 120.0
_LOG_LINES_SHOWN: Final = 40


def previous_server(directory: Path) -> Path:
    """The previous release's `server/` folder, written into `directory` from its Git object."""
    archive = subprocess.run(  # noqa: S603 - git, on this repository, a fixed commit
        ["git", "archive", "--format=tar", PREVIOUS_RELEASE, "server"],  # noqa: S607
        cwd=os.environ.get(REPOSITORY_VARIABLE) or _THIS_CHECKOUT,
        capture_output=True,
        check=False,
    )
    assert archive.returncode == 0, (
        f"This checkout cannot read the previous release {PREVIOUS_RELEASE}: "
        f"{archive.stderr.decode(errors='replace')}"
    )
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(directory, filter="data")
    return directory / "server"


def previous_release_configuration(server: Path, port: int) -> str:
    """The settings the previous release's server needs beside a test's: where it listens and
    the library it ships."""
    library = (server / "seed" / "library").as_posix()
    return f'\n[server]\nport = {port}\ndmw_library_seed_directory = "{library}"\n'


@contextmanager
def running(
    server: Path, local_configuration: Path, port: int, log: Path
) -> Iterator[httpx2.Client]:
    """The previous release's server, started on the settings file `local_configuration`, as a
    client of its API once it answers; stopped, by its own process, on exit. Its log goes to
    `log`, which a failed start shows."""
    environment = {
        name: value for name, value in os.environ.items() if not name.upper().startswith("DMW_")
    }
    environment |= {
        name: value for name, value in os.environ.items() if name.upper().startswith("DMW_TEST_")
    }
    environment[LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE] = str(local_configuration)
    # Its own `dmw` package, ahead of this one's editable install.
    environment["PYTHONPATH"] = str(server / "src")
    with log.open("ab") as output:
        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import sys; from dmw.entry_point import main; sys.exit(main())",
            ],
            cwd=server,
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    try:
        with httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=60.0) as client:
            _wait_until_live(process, client, log)
            yield client
    finally:
        process.terminate()
        try:
            process.wait(timeout=_STOPPED_WITHIN_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def _wait_until_live(process: subprocess.Popen[bytes], client: httpx2.Client, log: Path) -> None:
    deadline = time.monotonic() + _STARTED_WITHIN_SECONDS
    while True:
        assert process.poll() is None, f"The previous release stopped:\n{_tail(log)}"
        try:
            if client.get("/api/health/live").status_code == 200:
                return
        except httpx2.TransportError:
            pass
        assert time.monotonic() < deadline, f"The previous release did not start:\n{_tail(log)}"
        time.sleep(0.5)


def _tail(log: Path) -> str:
    return "\n".join(
        log.read_text(encoding="utf-8", errors="replace").splitlines()[-_LOG_LINES_SHOWN:]
    )
