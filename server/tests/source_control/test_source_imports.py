"""F4 (content.md D-18): imports into a corpus through a hosted source, all or none, and the
workspace that comes with the project."""

from __future__ import annotations

import io
import tarfile
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.source_imports import source_name_of
from dmw.content.public.git_host import (
    CloudImport,
    RefOrigin,
    SourceConnectionService,
    SourceImports,
    UpdatePolicy,
    UpdateRequestState,
    read_upload_archive,
)
from dmw.content.versioning.ports import RepositoryPath
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from tests.source_control.git_harness import GitHostHarness

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
WORKFLOW = "01a15e50-0000-7000-8000-000000000009@" + "a" * 40
ACTOR = UserId.generate()


def _tar(files: dict[str, bytes], *, link: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
        if link is not None:
            member = tarfile.TarInfo(link)
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/passwd"
            archive.addfile(member)
    return buffer.getvalue()


class _Imports:
    def __init__(self, tmp_path: Path) -> None:
        self.harness = GitHostHarness(tmp_path)
        self.connections = SourceConnectionService(self.harness.host)
        self.imports = SourceImports(self.harness.host, self.connections)

    def cloud(self, remote: str, corpus: CollectionId) -> CloudImport:
        return CloudImport(
            remote=remote,
            corpus_id=corpus,
            policy=UpdatePolicy.AUTOMATIC,
            branch="main",
            interval_seconds=None,
            workflow=WORKFLOW,
        )

    def repositories(self) -> list[str]:
        root = self.harness.host.root_directory
        return sorted(path.name for path in root.glob("*.git")) if root.exists() else []


async def test_a_cloud_import_creates_the_source_its_mirror_and_its_connection(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18, "Cloud: one operation, all or none".
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    head = upstream.commit("main", {"letters/one.txt": b"A\n"})

    imported = await setup.imports.from_cloud(
        project_id=PROJECT, request=setup.cloud(upstream.remote, corpus), actor=ACTOR
    )
    await setup.harness.host.fetch_mirror(imported.source.collection_id)
    await setup.connections.process_events(imported.source.collection_id)

    mirror = await setup.harness.host.mirror_of(imported.source.collection_id)
    assert mirror is not None
    assert mirror.remote == upstream.remote
    assert imported.connection.host == ACTOR
    pending = await setup.connections.pending(imported.source.collection_id)
    assert [(c.corpus_id, r.new_commit, r.state) for c, r in pending] == [
        (corpus, head, UpdateRequestState.PENDING)
    ]


@pytest.mark.parametrize("case", ["other_project", "unreachable_scheme", "bad_workflow"])
async def test_a_refused_cloud_import_leaves_nothing_behind(tmp_path: Path, case: str) -> None:
    # Spec: content.md D-18, "A failure before it removes the repository, so nothing is left".
    setup = _Imports(tmp_path)
    project = ProjectId.generate() if case == "other_project" else PROJECT
    corpus = await setup.harness.adopt(project, CollectionKind.CORPUS)
    before = setup.repositories()
    request = setup.cloud(
        "ftp://example.invalid/data.git" if case == "unreachable_scheme" else "file:///x.git",
        corpus,
    )
    if case == "bad_workflow":
        request = replace(request, workflow="not a version")

    with pytest.raises(DmwError) as raised:
        await setup.imports.from_cloud(project_id=PROJECT, request=request, actor=ACTOR)

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert await setup.harness.host.list_repositories(PROJECT, CollectionKind.SOURCE) == []
    assert setup.repositories() == before


async def test_an_upload_becomes_the_next_commit_of_the_corpus_upload_source(
    tmp_path: Path,
) -> None:
    # Spec: content.md D-18, "Local: documents".
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    assert await setup.imports.upload_source(corpus) is None
    source = await setup.imports.create_upload_source(
        corpus_id=corpus, workflow=WORKFLOW, actor=ACTOR
    )
    first_files = read_upload_archive(
        _tar({"Briefe/Größe 1.txt": b"eins\n", "./Briefe/zwei.md": b"# zwei\n"})
    )

    first = await setup.imports.upload(source, first_files, ACTOR)
    unchanged = await setup.imports.upload(source, first_files, ACTOR)
    second = await setup.imports.upload(
        source, read_upload_archive(_tar({"Briefe/zwei.md": b"# zwei, neu\n"})), ACTOR
    )

    assert first is not None
    assert unchanged is None
    assert second is not None
    store = setup.harness.provider.open(source.source.collection_id)
    entries = sorted(entry.path for entry in store.iter_tree_entries(second))
    assert entries == ["Briefe/zwei.md"]
    assert sorted(entry.path for entry in store.iter_tree_entries(first)) == [
        "Briefe/Größe 1.txt",
        "Briefe/zwei.md",
    ]
    assert store.read_file(second, RepositoryPath("Briefe/zwei.md")) is not None
    events = await setup.harness.host.events_after(source.source.collection_id, 0, 10)
    assert [(event.new, event.origin, event.actor) for event in events] == [
        (first, RefOrigin.API, ACTOR),
        (second, RefOrigin.API, ACTOR),
    ]
    await setup.connections.process_events(source.source.collection_id)
    pending = await setup.connections.pending(source.source.collection_id)
    assert [request.new_commit for _, request in pending] == [first, second]
    found = await setup.imports.upload_source(corpus)
    assert found is not None
    assert found.source.collection_id == source.source.collection_id


@pytest.mark.parametrize(
    ("remote", "name"),
    [
        ("https://example.org/hisqu/rg-data.git", "rg-data"),
        ("https://example.org/hisqu/Letters/", "Letters"),
        ("https://example.org", "Source"),
    ],
)
async def test_a_cloud_source_is_named_after_its_repository(remote: str, name: str) -> None:
    assert source_name_of(remote) == name


async def test_a_cloud_source_of_the_corpus_is_not_its_upload_source(tmp_path: Path) -> None:
    setup = _Imports(tmp_path)
    corpus = await setup.harness.adopt(PROJECT, CollectionKind.CORPUS)
    upstream = setup.harness.upstream()
    upstream.commit("main", {"a.txt": b"A\n"})
    await setup.imports.from_cloud(
        project_id=PROJECT, request=setup.cloud(upstream.remote, corpus), actor=ACTOR
    )

    assert await setup.imports.upload_source(corpus) is None


@pytest.mark.parametrize(
    ("body", "rule"),
    [
        (b"not a tar", "archive"),
        (_tar({}), "empty"),
        (_tar({"a.txt": b"A"}, link="b.txt"), "member_kind"),
        (_tar({"a.txt": b"A", "./a.txt": b"B"}), "duplicate_path"),
        (_tar({"../a.txt": b"A"}), "source_path"),
        (_tar({"a\\b.txt": b"A"}), "source_path"),
    ],
    ids=["not_tar", "empty", "link", "duplicate", "parent", "backslash"],
)
async def test_an_upload_archive_holds_plain_files_only(body: bytes, rule: str) -> None:
    with pytest.raises(DmwError) as raised:
        read_upload_archive(body)

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details["rule"] == rule


async def test_the_workspace_is_created_once_and_found_after(tmp_path: Path) -> None:
    # Spec: content.md D-18, "The workspace comes with the project (SC-2)".
    host = GitHostHarness(tmp_path).host

    first, created = await host.ensure_workspace(PROJECT, ACTOR)
    again, created_again = await host.ensure_workspace(PROJECT, UserId.generate())

    assert (created, created_again) == (True, False)
    assert first.kind is CollectionKind.WORKSPACE
    assert again.collection_id == first.collection_id
    assert len(await host.list_repositories(PROJECT, CollectionKind.WORKSPACE)) == 1
