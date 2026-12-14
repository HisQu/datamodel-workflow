"""Spec: `import_connections_repin.py`, the move the orchestrator asked for and Johannes allowed
on 14 Dec 13:09 ("Yes get it all done pls and ship today if possible"). A connection pinned to
an earlier version of a DMW-library import Workflow moves to the version its project offers when
that version takes the kind of file its source holds; one whose source holds the other kind
stays, and so does one on a project's own import Workflow. Its requests, a started Run's
included, stay as they are, and a second start moves nothing. Fictional data, no database."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.source_versions import SourceVersionReads
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.public.git_host import MirrorIn, RequestProgress, UpdatePolicy, UpdateRequestState
from dmw.content.public.services import repin_import_connections
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.source_control.git_harness import GitHostHarness

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.public.git_host import SourceConnection
    from dmw.content.services.content_module import ContentModule
    from dmw.kernel.ids import CollectionId

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
LIBRARY = ProjectId.generate()
RECORDS = "01a15e50-0000-7000-8000-00000000000a"
INGEST = "01a15e50-0000-7000-8000-00000000000b"
OWN = "01a15e50-0000-7000-8000-00000000000c"
RECORDS_FIRST = f"{RECORDS}@{'1' * 40}"
"""The records Workflow's first version: it states no purpose, so it takes documents."""
RECORDS_NEXT = f"{RECORDS}@{'2' * 40}"
"""Its version the project offers: it imports document records."""
INGEST_FIRST = f"{INGEST}@{'1' * 40}"
"""Ingest's version that ended at a proposal (Felix's connection)."""
INGEST_NEXT = f"{INGEST}@{'2' * 40}"
OWN_FIRST = f"{OWN}@{'1' * 40}"
"""An import Workflow of the project's own, not the DMW library's."""
OWN_NEXT = f"{OWN}@{'2' * 40}"
HOST = UserId.generate()


def _offered(reference: str, library: ProjectId, purpose: WorkflowPurpose) -> SimpleNamespace:
    return SimpleNamespace(
        reference=VersionRef.parse(reference),
        library=library,
        purpose=purpose,
        reads_source_version=True,
        abstract=False,
    )


@dataclass(frozen=True, slots=True)
class _Library:
    """The project's offered Workflows, as module B's process reads list them."""

    async def latest_version(self, project: ProjectId) -> CollectionVersionRef:
        assert project == PROJECT
        return CollectionVersionRef.parse(f"{ProjectId.generate()}@{'3' * 40}")

    async def list_workflows(
        self, _version: CollectionVersionRef, *, text_filter: str | None
    ) -> SimpleNamespace:
        assert text_filter is None
        return SimpleNamespace(
            workflows=[
                _offered(RECORDS_NEXT, LIBRARY, WorkflowPurpose.IMPORT_DOCUMENT_RECORDS),
                _offered(INGEST_NEXT, LIBRARY, WorkflowPurpose.IMPORT_UPSTREAM),
                _offered(OWN_NEXT, PROJECT, WorkflowPurpose.IMPORT_UPSTREAM),
            ]
        )


async def _connected(
    harness: GitHostHarness, files: dict[str, bytes], workflow: str
) -> SourceConnection:
    """A source mirrored from an upstream holding `files`, followed by a new corpus."""
    host = harness.host
    created = await host.create(
        project_id=PROJECT, kind=CollectionKind.SOURCE, name="Fictional", actor=HOST
    )
    source: CollectionId = created.collection_id
    upstream = harness.upstream()
    upstream.commit("main", files)
    await host.configure_mirror(source, MirrorIn(upstream.remote, ("main",), None))
    await host.fetch_mirror(source)
    view = await harness.connections().connect(
        source_id=source,
        corpus_id=await harness.adopt(PROJECT, CollectionKind.CORPUS),
        branch="main",
        policy=UpdatePolicy.AUTOMATIC,
        workflow=workflow,
        host=HOST,
    )
    return view.connection


async def test_library_import_connections_move_by_kind_and_runs_keep_theirs(
    tmp_path: Path,
) -> None:
    harness = GitHostHarness(tmp_path)
    connections = harness.connections()
    records = await _connected(harness, {"register.jsonl": b'{"key": "1/1"}\n'}, RECORDS_FIRST)
    documents = await _connected(harness, {"letters/ortwin.txt": b"Ortwin.\n"}, RECORDS_FIRST)
    current = await _connected(harness, {"volume.jsonl": b'{"key": "2/1"}\n'}, RECORDS_NEXT)
    ingest = await _connected(harness, {"letters/gisela.txt": b"Gisela.\n"}, INGEST_FIRST)
    own = await _connected(harness, {"letters/hiltrud.txt": b"Hiltrud.\n"}, OWN_FIRST)
    # An import in progress: its Run started on the first version.
    (request,) = records.requests
    started = RequestProgress(request.new_commit, UpdateRequestState.STARTED, thread="run-1")
    await connections.mark(records.source_id, records.connection_id, started)
    library = _Library()
    content = cast(
        "ContentModule",
        SimpleNamespace(
            source_connections=connections,
            hosting=harness.host,
            source_versions=SourceVersionReads(harness.host, maximum_selected_bytes=1_000_000),
            project_content=library,
            process_contracts=library,
        ),
    )

    report = await repin_import_connections(content, LIBRARY)

    assert (report.moved, report.kept_other_kind, report.unreadable) == (2, 1, 0)
    by_id = {c.connection_id: c for c in await connections.all_connections()}
    assert by_id[records.connection_id].workflow == RECORDS_NEXT
    assert by_id[documents.connection_id].workflow == RECORDS_FIRST, "its version takes documents"
    assert by_id[current.connection_id].workflow == RECORDS_NEXT
    assert by_id[ingest.connection_id].workflow == INGEST_NEXT, "documents move to merging Ingest"
    assert by_id[own.connection_id].workflow == OWN_FIRST, "a project's own Workflow stays"
    (kept,) = by_id[records.connection_id].requests
    assert (kept.state, kept.thread) == (UpdateRequestState.STARTED, "run-1")

    again = await repin_import_connections(content, LIBRARY)
    assert (again.moved, again.nothing_to_move) == (0, True), "a second start moves nothing"
