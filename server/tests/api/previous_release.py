"""The release an installation runs before this one, started as itself (tests/api/old_release.py)
on a test's own settings file and database. So a test can install the library that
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
import tarfile
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.seeding.review_reads import WITHOUT_BLOCKS, open_conflicts, review_path
from tests.api.library_extraction import LIBRARY
from tests.api.old_release import (
    REPOSITORY_VARIABLE,
    _administrator_with_project,
    git_in,
    load_seed,
    previous_release_configuration,
    running,
)
from tests.api.shipped_library import _change_sets, shipped_load_outcome
from tests.api.test_dmw_library import _installing, _latest, _pins, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.stored_state import StoredState, built_once
from tests.support import clear_dmw_environment, unused_local_port

if TYPE_CHECKING:
    from collections.abc import Iterator

    import httpx2
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings

PREVIOUS_RELEASE_VARIABLE: Final = "DMW_TEST_PREVIOUS_RELEASE"
"""Names the previous release's commit (scripts/deployed_release.py, its VARIABLE)."""
_THIS_CHECKOUT: Final = Path(__file__).resolve().parents[3]
GATE_HEAD: Final = ".gate-head"
"""The file in which the gate's snapshot names its commit (scripts/gate_runner/local_run.py)."""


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
