"""Spec: a seed carries an upstream repository's files byte for byte, each pinned by SHA-256, and
the loader makes them a hosted source of the project without reaching the upstream
(seeding/hosted_sources.py; a private repository a fresh installation cannot fetch). The carried
commit has one ID everywhere, a second load changes nothing, a `main` that moved on is kept, and
a file that differs from its pin stops the seed. A real server and real Git, fictional files."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Final

import pytest

from dmw.seeding.api_client import DmwApiClient
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.hosted_sources import HostedSourceSeed, carried_commit_id, seed_hosted_sources
from dmw.seeding.urllib_transport import UrllibTransport
from tests.content.corpus.test_corpus_lookup_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.source_control.live_git import commit_file, git, live_server

pytestmark = pytest.mark.mongo_integration

VIEWER: Final = b"class Viewer:\n    pass\n"
"""A fictional file standing in for the carried upstream one."""


def _seed(folder: Path, content: bytes = VIEWER) -> HostedSourceSeed:
    carried = folder / "carried" / "src" / "viewer.py"
    carried.parent.mkdir(parents=True)
    carried.write_bytes(content)
    return HostedSourceSeed.model_validate(
        {
            "name": "Fictional-Viewer",
            "directory": "carried",
            "upstream": {
                "repository": "https://example.invalid/fictional/viewer",
                "commit": "0" * 40,
                "committed_at": "2026-10-27T20:47:01Z",
            },
            "files": [{"path": "src/viewer.py", "sha256": hashlib.sha256(VIEWER).hexdigest()}],
        }
    )


def test_the_carried_files_become_the_sources_main_once(tmp_path: Path) -> None:
    source = _seed(tmp_path / "seed")
    expected = carried_commit_id(source, tmp_path / "seed" / "carried")
    with live_server(tmp_path / "server") as live:
        origin = f"http://127.0.0.1:{live.port}"
        api = DmwApiClient(UrllibTransport(origin, 60))
        api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)

        first = seed_hosted_sources(
            api, live.project_id, (source,), seed_directory=tmp_path / "seed", origin=origin
        )
        again = seed_hosted_sources(
            api, live.project_id, (source,), seed_directory=tmp_path / "seed", origin=origin
        )

        (pushed,) = first
        assert (pushed.commit, pushed.outcome) == (expected, "pushed")
        assert [(report.repository_id, report.outcome) for report in again] == [
            (pushed.repository_id, "present")
        ]
        clone = tmp_path / "clone"
        remote = live.remote(pushed.repository_id, live.issue_token())
        assert git("clone", "--quiet", remote, str(clone), cwd=tmp_path).returncode == 0
        assert (clone / "src" / "viewer.py").read_bytes() == VIEWER, "byte for byte"

        moved = commit_file(clone, "NOTES.md", b"A curator's later change.\n")
        assert git("push", "--quiet", "origin", "main", cwd=clone).returncode == 0
        (kept,) = seed_hosted_sources(
            api, live.project_id, (source,), seed_directory=tmp_path / "seed", origin=origin
        )
        assert kept.outcome == f"kept at {moved}", "a seed never resets a source"


def test_a_file_that_differs_from_its_pin_stops_the_seed(tmp_path: Path) -> None:
    source = _seed(tmp_path, content=VIEWER.replace(b"pass", b"...  "))

    with pytest.raises(SeedingFailedError, match="not the pinned"):
        carried_commit_id(source, tmp_path / "carried")


def test_a_seed_named_by_a_relative_folder_loads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`just seed-rg` names the seed `seed/rg`, relative to `server/` (review R2-1)."""
    source = _seed(tmp_path)
    expected = carried_commit_id(source, tmp_path / "carried")
    monkeypatch.chdir(tmp_path)

    assert carried_commit_id(source, Path("carried")) == expected
