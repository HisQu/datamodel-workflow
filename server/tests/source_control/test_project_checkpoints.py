"""A project checkpoint as a Git bundle (ADR-0042; requirements §11, F6; Johannes, 2 Nov:
"Anyone who reads a project downloads its whole Git as one bundle file, and can mirror it to
their own Git when needed"). Real repositories and the real `git`; records in memory.
Fictional data only."""

from __future__ import annotations

import asyncio
import json
import os
import select
import shutil
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.checkpoints.service import STAGING_DIRECTORY_NAME, ProjectCheckpoints
from dmw.content.git_host.checkpoints.staging import write_bundle
from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from tests.content.support import TEST_COMMITTER
from tests.source_control.git_harness import GitHostHarness
from tests.source_control.live_git import GIT, git

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(shutil.which("git") is None, reason="git is not on PATH"),
]

TAKEN_AT = datetime(2026, 11, 2, 9, 30, tzinfo=UTC)
CHANGE_SET = "01a15e50-0000-7000-8000-0000000000c5"


@dataclass(frozen=True, slots=True)
class _Letters:
    """A fictional project with each kind of repository, and one repository of another."""

    harness: GitHostHarness
    project: ProjectId
    content: CollectionId
    first: CollectionId
    second: CollectionId
    workspace: CollectionId
    archived: CollectionId
    commits: dict[str, GitObjectId]


def _point(
    harness: GitHostHarness, repository: CollectionId, ref: str, commit: GitObjectId
) -> None:
    harness.provider.open(repository).update_references(
        [ReferenceUpdate(ReferenceName(ref), None, commit)]
    )


def _refs(repository: Path) -> dict[str, str]:
    listed = git("for-each-ref", "--format=%(objectname) %(refname)", cwd=repository)
    assert listed.returncode == 0, listed.output
    return {
        name: target for target, name in (line.split(" ") for line in listed.output.splitlines())
    }


async def _letters(tmp_path: Path) -> _Letters:
    harness = GitHostHarness(tmp_path)
    project = ProjectId.generate()
    content = await harness.adopt(project, CollectionKind.PROJECT_CONTENT)
    first = await harness.adopt(project, CollectionKind.SOURCE)
    second = await harness.adopt(project, CollectionKind.SOURCE)
    workspace = await harness.adopt(project, CollectionKind.WORKSPACE)
    archived = await harness.adopt(project, CollectionKind.CORPUS)
    elsewhere = await harness.adopt(ProjectId.generate(), CollectionKind.SOURCE)
    start = harness.deliver(content, None, {"model.ttl": b"# fictional start\n"})
    commits = {
        "start": start,
        "merged": harness.deliver(content, start, {"model.ttl": b"# fictional model\n"}),
        "first": harness.deliver(first, None, {"register.txt": b"Fabelbach, first entry."}),
        "second": harness.deliver(second, None, {"register.txt": b"Waldhausen, an entry."}),
        "work": harness.deliver(workspace, None, {"notes.md": b"Fictional notes."}),
        "corpus": harness.deliver(archived, None, {"documents.jsonl": b"{}\n"}),
    }
    upstream_only = harness.deliver(first, commits["first"], {"register.txt": b"Upstream only."})
    for repository, ref, commit in (
        (content, "refs/heads/main", commits["merged"]),
        (content, "refs/dmw/start", start),
        (content, f"refs/dmw/change-sets/{CHANGE_SET}/merged", commits["merged"]),
        (first, "refs/heads/main", commits["first"]),
        (first, "refs/dmw/mirror/main", upstream_only),
        (first, "refs/namespaces/q/refs/heads/main", upstream_only),
        (second, "refs/heads/main", commits["second"]),
        (workspace, "refs/heads/users/u1/work", commits["work"]),
        (archived, "refs/heads/main", commits["corpus"]),
        (elsewhere, "refs/heads/main", harness.deliver(elsewhere, None, {"x": b"y"})),
    ):
        _point(harness, repository, ref, commit)
    await harness.records.collections.archive(archived, TAKEN_AT)
    return _Letters(harness, project, content, first, second, workspace, archived, commits)


async def _downloaded(letters: _Letters, tmp_path: Path) -> Path:
    """The checkpoint as a reader saves it; its folder on the server is gone after."""
    checkpoints = ProjectCheckpoints(
        letters.harness.host,
        git_executable=GIT,
        timeout_seconds=120,
        committer=TEST_COMMITTER,
        now=lambda: TAKEN_AT,
    )
    written = await checkpoints.bundle(letters.project, project_name="Fictional letters")
    assert written.file_name == "fictional-letters-checkpoint-2026-11-02.bundle"
    bundle = tmp_path / written.file_name
    bundle.write_bytes(b"".join([chunk async for chunk in written.stream()]))
    assert written.size_bytes == bundle.stat().st_size
    staging = letters.harness.host.root_directory / STAGING_DIRECTORY_NAME
    assert list(staging.iterdir()) == []
    return bundle


async def test_a_checkpoint_holds_every_repository_of_the_project_and_nothing_else(
    tmp_path: Path,
) -> None:
    # Spec: ADR-0042 D1-D3: every repository of the project, archived ones included, each
    # ref under its kind and ID (SC-22: two sources' `main` stay apart); DMW's never-moved
    # refs as tags; tracking and intake refs left out; another project's repository absent;
    # `checkpoint.json` on HEAD.
    letters = await _letters(tmp_path)
    commits = letters.commits
    bundle = await _downloaded(letters, tmp_path)

    assert git("clone", "--mirror", str(bundle), "restored.git", cwd=tmp_path).returncode == 0
    restored = tmp_path / "restored.git"
    refs = _refs(restored)
    assert refs == {
        f"refs/heads/project_content/{letters.content}/main": str(commits["merged"]),
        f"refs/tags/project_content/{letters.content}/dmw/start": str(commits["start"]),
        f"refs/tags/project_content/{letters.content}/dmw/change-sets/{CHANGE_SET}/merged": str(
            commits["merged"]
        ),
        f"refs/heads/source/{letters.first}/main": str(commits["first"]),
        f"refs/heads/source/{letters.second}/main": str(commits["second"]),
        f"refs/heads/workspace/{letters.workspace}/users/u1/work": str(commits["work"]),
        f"refs/heads/corpus/{letters.archived}/main": str(commits["corpus"]),
        "refs/heads/dmw-checkpoint": refs["refs/heads/dmw-checkpoint"],
    }
    shown = git("show", "HEAD:checkpoint.json", cwd=restored)
    assert shown.returncode == 0, shown.output
    manifest = json.loads(shown.output)
    assert manifest["format"] == "dmw-checkpoint/1"
    assert manifest["project"] == {"id": str(letters.project), "name": "Fictional letters"}
    listed = {repository["id"]: repository for repository in manifest["repositories"]}
    assert set(listed) == {
        str(letters.content),
        str(letters.first),
        str(letters.second),
        str(letters.workspace),
        str(letters.archived),
    }
    assert listed[str(letters.archived)]["archived"] is True
    assert git("fsck", "--full", cwd=restored).returncode == 0


async def test_one_repository_comes_back_by_hand_under_its_own_names(tmp_path: Path) -> None:
    # Spec: ADR-0042 D4: `git fetch --no-tags` with the two refspecs the manifest names
    # fetches one repository's refs back from the bundle under their original names, and
    # nothing of another repository. Without `--no-tags`, Git also follows the checkpoint's
    # tags that point at what it fetched.
    letters = await _letters(tmp_path)
    bundle = await _downloaded(letters, tmp_path)
    assert git("clone", "--mirror", str(bundle), "checkpoint.git", cwd=tmp_path).returncode == 0
    shown = git("show", "HEAD:checkpoint.json", cwd=tmp_path / "checkpoint.git")
    listed = {entry["id"]: entry for entry in json.loads(shown.output)["repositories"]}

    restored = tmp_path / "project-content.git"
    assert git("init", "--bare", str(restored), cwd=tmp_path).returncode == 0
    refspecs = listed[str(letters.content)]["restore_refspecs"]
    fetched = git("fetch", "--no-tags", str(bundle), *refspecs, cwd=restored)

    assert fetched.returncode == 0, fetched.output
    assert _refs(restored) == {
        "refs/heads/main": str(letters.commits["merged"]),
        "refs/dmw/start": str(letters.commits["start"]),
        f"refs/dmw/change-sets/{CHANGE_SET}/merged": str(letters.commits["merged"]),
    }


@pytest.mark.skipif(sys.platform != "linux", reason="the group kill is POSIX; checked on Linux")
async def test_at_the_deadline_git_dies_with_what_it_started(tmp_path: Path) -> None:
    # Spec: ADR-0042 D4 and the deadline rule (a remote or child call has a deadline that
    # kills its process on expiry): `git bundle create` starts `pack-objects`; at the
    # deadline both stop. A fake `git` stands in, whose child would otherwise sleep on while
    # holding a FIFO open; the FIFO's reader sees its end only once the child is gone.
    child_output = tmp_path / "child.fifo"
    reader = _fifo_reader(child_output)
    try:
        fake_git = tmp_path / "fake-git"
        fake_git.write_text(
            '#!/bin/sh\ncase "$*" in *update-ref*) cat >/dev/null; exit 0;; esac\n'
            f'{{ printf started; exec sleep 60; }} > "{child_output}" &\nwait\n',
            encoding="utf-8",
        )
        fake_git.chmod(0o755)

        # With only `git` killed, the child keeps its stderr pipe open and waiting for `git`
        # never ends: the bound turns that into a failure.
        async with asyncio.timeout(10):
            with pytest.raises(DmwError) as raised:
                await write_bundle(
                    tmp_path,
                    [],
                    tmp_path / "x.bundle",
                    git_executable=str(fake_git),
                    timeout_seconds=1,
                )

        assert raised.value.details["rule"] == "timeout"
        assert await asyncio.to_thread(_writer_gone_within, reader, 5.0)
    finally:
        os.close(reader)


def _fifo_reader(path: Path) -> int:
    """A FIFO at `path`, opened for reading without waiting for its writer."""
    if sys.platform != "win32":
        os.mkfifo(path)
        return os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    else:  # noqa: RET505 - spelled out, mypy checks each platform's branch without "unreachable"
        raise NotImplementedError


def _writer_gone_within(reader: int, seconds: float) -> bool:
    """Whether the child wrote `started` and then closed its end within `seconds`: the end of
    the FIFO comes when its last writer is gone. Waits for those events, never by sleeping."""
    received = b""
    while True:
        readable, _, _ = select.select([reader], [], [], seconds)
        if not readable:
            return False
        chunk = os.read(reader, 64)
        if not chunk:
            return received == b"started"
        received += chunk


async def test_a_failed_checkpoint_leaves_nothing_behind(tmp_path: Path) -> None:
    # Spec: ADR-0042 D4 and AGENTS.md (temporary things clean themselves up on every exit
    # path): a `git` that cannot run fails the download and removes its folder.
    harness = GitHostHarness(tmp_path)
    project = ProjectId.generate()
    content = await harness.adopt(project, CollectionKind.PROJECT_CONTENT)
    _point(harness, content, "refs/heads/main", harness.deliver(content, None, {"a": b"b"}))
    checkpoints = ProjectCheckpoints(
        harness.host,
        git_executable=str(tmp_path / "no-git-here"),
        timeout_seconds=120,
        committer=TEST_COMMITTER,
        now=lambda: TAKEN_AT,
    )

    with pytest.raises(DmwError) as raised:
        await checkpoints.bundle(project, project_name="Fictional letters")

    assert raised.value.code is ErrorCode.CONTENT_STORE_FAILED
    assert list((harness.host.root_directory / STAGING_DIRECTORY_NAME).iterdir()) == []
