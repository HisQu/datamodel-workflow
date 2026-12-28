"""An earlier release of DMW, started as itself: its `server/` tree, read from its Git object, runs
in a child process with this environment's Python, on a test's own settings file and database.
Fictional data only.

This module only starts and feeds an old release. Which release, and what a test proves with it,
is its users': tests/api/previous_release.py, and the stored stage of
tests/api/process_ontology_stage.py, whose record holds this file's hash: a change here asks for
that stage's rebuild."""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
from functools import partial
from typing import TYPE_CHECKING, Final

import httpx2

from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE
from tests.api.test_dmw_library import _log_in_headers, _wait_for
from tests.content.mongo_support import SETUP_TOKEN
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

REPOSITORY_VARIABLE: Final = "DMW_TEST_REPOSITORY"
_STARTED_WITHIN_SECONDS: Final = 180.0
_ANSWERED_WITHIN_SECONDS: Final = 600.0
"""One answer; from the test's own limit, 3000 s (tests/time_limits.py): the slowest passed run of
the RG-like upgrade took 2141 s (f090261be, 26 Dec), so an answer that hangs ends here first, by
name. 60 s ran out on its ontology checks (#360), which make two check runs of up to 150 s each."""
_STOPPED_WITHIN_SECONDS: Final = 120.0
_LOADED_WITHIN_SECONDS: Final = 600.0
_GIT_WITHIN_SECONDS: Final = 120.0
_LOG_LINES_SHOWN: Final = 40


def git_in(repository: Path | str, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    """Git on this repository, ended past `_GIT_WITHIN_SECONDS` (an archive of server/ takes
    seconds)."""
    return subprocess.run(  # noqa: S603 - git, on this repository
        ["git", *arguments],  # noqa: S607
        cwd=repository,
        capture_output=True,
        timeout=_GIT_WITHIN_SECONDS,
        check=False,
    )


def previous_release_configuration(server: Path, port: int) -> str:
    """The settings the previous release's server needs beside a test's: where it listens and
    the library it ships."""
    library = (server / "seed" / "library").as_posix()
    return f'\n[server]\nport = {port}\ndmw_library_seed_directory = "{library}"\n'


@contextlib.contextmanager
def running(
    server: Path, local_configuration: Path, port: int, log: Path
) -> Iterator[httpx2.Client]:
    """The previous release's server, started on the settings file `local_configuration`, as a
    client of its API once it answers; stopped, by its own process, on exit. Its log goes to
    `log`, which a failed start shows."""
    environment = _own_environment(server)
    environment[LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE] = str(local_configuration)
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
        with httpx2.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=_ANSWERED_WITHIN_SECONDS
        ) as client:
            _wait_for(
                partial(_live, process, client, log),
                within=_STARTED_WITHIN_SECONDS,
                failure=f"The previous release did not start in time; see {log}.",
            )
            try:
                yield client
            except httpx2.ReadTimeout as error:
                message = (
                    f"The previous release did not answer {error.request.method} "
                    f"{error.request.url.path} within {_ANSWERED_WITHIN_SECONDS:g} s:\n{_tail(log)}"
                )
                raise AssertionError(message) from error
    finally:
        process.terminate()
        try:
            process.wait(timeout=_STOPPED_WITHIN_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def load_seed(
    server: Path,
    port: int,
    seed: str,
    *,
    project: str,
    email: str,
    password: str,
    flags: tuple[str, ...] = (),
) -> str:
    """Load the previous release's seed `seed/<seed>` into the project named `project` with
    that release's own loader (`dmw-seed-processes`), as a person loads it on an installation;
    what the loader printed. The loader asks its server for the library first."""
    loaded = subprocess.run(  # noqa: S603 - the previous release's own loader
        [
            sys.executable,
            "-c",
            "import sys; from dmw.seeding.command import main; sys.exit(main())",
            *("--project", project, "--email", email, "--password-stdin"),
            *("--server", f"http://127.0.0.1:{port}", "--seed-directory", f"seed/{seed}"),
            *flags,
        ],
        cwd=server,
        env=_own_environment(server),
        input=password,
        capture_output=True,
        text=True,
        timeout=_LOADED_WITHIN_SECONDS,
        check=False,
    )
    assert loaded.returncode == 0, f"The previous release's loader stopped:\n{loaded.stderr}"
    return loaded.stdout


def _own_environment(server: Path) -> dict[str, str]:
    """This process's environment without DMW settings (DMW_TEST_ ones stay), with the
    previous release's own `dmw` package ahead of this one's editable install."""
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith("DMW_") or name.upper().startswith("DMW_TEST_")
    }
    environment["PYTHONPATH"] = str(server / "src")
    return environment


def _live(process: subprocess.Popen[bytes], client: httpx2.Client, log: Path) -> bool | None:
    """True once the server answers; fails at once when its process has stopped."""
    assert process.poll() is None, f"The previous release stopped:\n{_tail(log)}"
    try:
        live = client.get("/api/health/live", timeout=_STARTED_WITHIN_SECONDS)
    except httpx2.TransportError:
        return None
    return True if live.status_code == 200 else None


def _tail(log: Path) -> str:
    return "\n".join(
        log.read_text(encoding="utf-8", errors="replace").splitlines()[-_LOG_LINES_SHOWN:]
    )


def _administrator_with_project(client: httpx2.Client) -> tuple[dict[str, str], str]:
    """The first administrator, signed in, and a project they made, which starts with the
    DMW library as a new project does."""
    created = client.post(
        "/api/accounts/first-administrator",
        json={
            "setup_token": SETUP_TOKEN,
            "email": ADMINISTRATOR_EMAIL,
            "password": PASSWORD,
            "display_name": "Ada Fictional",
        },
    )
    assert created.status_code == 201, created.text
    headers = _log_in_headers(client)
    project = client.post("/api/projects", json={"name": "Fictional letters"}, headers=headers)
    assert project.status_code == 201, project.text
    return headers, str(project.json()["id"])
