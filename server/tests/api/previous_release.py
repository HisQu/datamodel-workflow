"""The release an installation runs before this one, started as itself: its `server/` tree, read
from the Git object of the previous release, runs in a child process with this environment's
Python, on a test's own settings file and database. So a test can install the library that
release shipped, with that release's code, and then start this release over the same store, as
a deploy does (docs/deploy.md D-12). Fictional data only.

Which release that is, the deploy record says: the newest `deployed/` tag the tested commit
reaches (scripts/deployed_release.py), which the gate resolves where the tags are and passes in
`DMW_TEST_PREVIOUS_RELEASE`. Without it the tests fail closed and say how to name it. It reads
the commit from the repository `DMW_TEST_REPOSITORY` names: the gate's checkout, as its snapshot is
no Git work tree (scripts/gate_runner/containers.py). A fleet job's checkout carries every
commit its own reaches (checkout_commit.py), and the previous release is an ancestor of every
later one. Elsewhere it reads this checkout's. When the dependencies of the two releases differ,
the child fails to start, and says so.

It installs its library once a run (`previous_install`): it replays the library's whole history,
for minutes, and each upgrade test starts it again on a copy of the store that left."""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import httpx2
import pytest

from dmw.kernel.config.loader import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE
from dmw.seeding.review_reads import WITHOUT_BLOCKS, open_conflicts, review_path
from tests.api.library_extraction import LIBRARY
from tests.api.shipped_library import _change_sets, shipped_load_outcome
from tests.api.test_dmw_library import _installing, _latest, _log_in_headers, _pins, _wait_for
from tests.content.mongo_support import SETUP_TOKEN, mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.stored_state import StoredState, built_once
from tests.support import clear_dmw_environment, unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings

PREVIOUS_RELEASE_VARIABLE: Final = "DMW_TEST_PREVIOUS_RELEASE"
"""Names the previous release's commit (scripts/deployed_release.py, its VARIABLE)."""
REPOSITORY_VARIABLE: Final = "DMW_TEST_REPOSITORY"
_THIS_CHECKOUT: Final = Path(__file__).resolve().parents[3]
GATE_HEAD: Final = ".gate-head"
"""The file in which the gate's snapshot names its commit (scripts/gate_runner/local_run.py)."""
_STARTED_WITHIN_SECONDS: Final = 180.0
_ANSWERED_WITHIN_SECONDS: Final = 600.0
"""One answer; from the test's own limit, 3000 s (tests/time_limits.py): the slowest passed run of
the RG-like upgrade took 2141 s (f090261be, 26 Dec), so an answer that hangs ends here first, by
name. 60 s ran out on its ontology checks (#360), which make two check runs of up to 150 s each."""
_STOPPED_WITHIN_SECONDS: Final = 120.0
_LOADED_WITHIN_SECONDS: Final = 600.0
_GIT_WITHIN_SECONDS: Final = 120.0
_LOG_LINES_SHOWN: Final = 40


@dataclass(frozen=True, slots=True)
class UpgradedStore:
    """One test's store, which the previous release starts on first and this release after."""

    server: Path
    """The previous release's `server/` folder."""
    port: int
    folder: Path
    settings: DmwSettings
    log: Path

    def previous(self) -> contextlib.AbstractContextManager[httpx2.Client]:
        """A start of the previous release on the store (`running`)."""
        return running(self.server, self.folder / "local.toml", self.port, self.log)

    def candidate(self, library: Path = LIBRARY) -> TestClient:
        """A start of this release on the store, with the library it ships, or with `library`
        (shipped_library.next_release: one that differs from what the previous release ships)."""
        return _installing(self.settings, self.folder, library)

    def load_previous_seed(
        self, seed: str, *, project: str, email: str, password: str, flags: tuple[str, ...] = ()
    ) -> str:
        """`load_seed` on the previous release's running server."""
        return load_seed(
            self.server,
            self.port,
            seed,
            project=project,
            email=email,
            password=password,
            flags=flags,
        )


@dataclass(frozen=True, slots=True)
class PreviousInstall:
    """What the previous release left, stopped and stored, once it had installed its library and
    moved to it the project its first administrator had made."""

    state: StoredState
    library: str
    project: str


@pytest.fixture(scope="session")
def previous_install(tmp_path_factory: pytest.TempPathFactory) -> PreviousInstall:
    """The previous release's install, the same for every test of the run."""
    release = previous_release()
    return built_once(tmp_path_factory, f"installed-{release}", partial(_install, release))


def _install(release: str, directory: Path) -> PreviousInstall:
    with pytest.MonkeyPatch.context() as patch:
        # Session fixtures start before the autouse `isolated_environment`.
        clear_dmw_environment(patch)
        with upgraded_store(directory, release) as store:
            with store.previous() as client:
                administrator, project = _administrator_with_project(client)
                library = _installed(client, administrator)
                shipped = _latest(client, administrator, library)
                _wait_for(partial(_pins, client, administrator, project))
                assert _pins(client, administrator, project) == {library: shipped}
            return PreviousInstall(StoredState.read(store.settings, store.folder), library, project)


@contextlib.contextmanager
def upgraded_store(
    directory: Path, release: str | None = None, *, installed: StoredState | None = None
) -> Iterator[UpgradedStore]:
    """A store of its own in `directory`, its database given back on exit, which `release`
    starts on first: the previous release (previous_release) unless a test names another. It
    starts empty, or as a copy of what that release `installed`."""
    server = previous_server(directory / "previous", release or previous_release())
    port = unused_local_port()
    folder = directory / "store"
    folder.mkdir()
    settings = mongo_test_settings(
        folder, extra_configuration=previous_release_configuration(server, port)
    )
    try:
        if installed is not None:
            installed.copy_into(settings, folder)
        yield UpgradedStore(server, port, folder, settings, directory / "previous.log")
    finally:
        release_test_database(settings)


def previous_release() -> str:
    """The commit the deploy record names as the release before this one."""
    named = os.environ.get(PREVIOUS_RELEASE_VARIABLE, "").strip()
    assert named, (
        f"{PREVIOUS_RELEASE_VARIABLE} names no previous release. `just gate` sets it from the "
        "newest deployed/ tag the tested commit reaches; outside the gate, set it to "
        "`python scripts/deployed_release.py newest`. If that finds none, fetch the tags "
        "(`git fetch origin --tags`); a deploy records its tag with "
        "`python scripts/deployed_release.py tag <deployed commit>`."
    )
    return named


def previous_server(directory: Path, release: str) -> Path:
    """`release`'s `server/` folder, written into `directory` from its Git object. Fails unless
    it is an ancestor of the commit under test: a test against a release that is no earlier
    state of this one proves no upgrade."""
    repository = os.environ.get(REPOSITORY_VARIABLE) or _THIS_CHECKOUT
    tested = _tested_commit()
    ancestor = git_in(repository, "merge-base", "--is-ancestor", release, tested)
    assert ancestor.returncode == 0, (
        f"The release {release} is no ancestor of {tested}: merge the integration branch, "
        f"which holds what live runs. {ancestor.stderr.decode(errors='replace')}"
    )
    archive = git_in(repository, "archive", "--format=tar", release, "server")
    assert archive.returncode == 0, (
        f"This checkout cannot read the release {release}: "
        f"{archive.stderr.decode(errors='replace')}"
    )
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(directory, filter="data")
    return directory / "server"


def _tested_commit() -> str:
    """The commit under test: the one the gate's snapshot names, else this checkout's HEAD."""
    named = _THIS_CHECKOUT / GATE_HEAD
    return named.read_text(encoding="utf-8").strip() if named.is_file() else "HEAD"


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


def _installed(client: httpx2.Client, headers: dict[str, str]) -> str:
    """The library this start installed, once its load has ended; a failed load names its
    reason and each seed proposal it left open, with that proposal's conflicts."""
    outcome = shipped_load_outcome(client, headers)
    if outcome["state"] != "installed":
        library = next(
            str(project["id"])
            for project in client.get("/api/projects", headers=headers).json()
            if project["installation_owned"]
        )
        left = {
            change_set: _conflicts(client, headers, change_set)
            for change_set in _change_sets(client, headers, library, "open")
        }
        pytest.fail(f"The DMW library failed: {outcome['reason']}\nOpen, with conflicts: {left}")
    return str(outcome["project_id"])


def _conflicts(client: httpx2.Client, headers: dict[str, str], change_set: str) -> object:
    review = client.get(f"/api{review_path(change_set)}", params=WITHOUT_BLOCKS, headers=headers)
    assert review.status_code == 200, review.text
    body: JsonValue = review.json()
    found = open_conflicts(body)
    return None if found is None else sorted(found)
