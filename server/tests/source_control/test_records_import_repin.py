"""Spec: `records_import_repin.py`, the move the orchestrator asked for and Johannes allowed on
14 Dec 13:09 ("Yes get it all done pls and ship today if possible"). A connection pinned to an
earlier version of a Workflow whose offered version imports document records moves to that
version when its source holds records; one whose source holds documents stays. Its requests,
a started Run's included, stay as they are, and a second start moves nothing. Fictional data,
no database."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.source_versions import SourceVersionReads
from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.public.git_host import MirrorIn, RequestProgress, UpdatePolicy, UpdateRequestState
from dmw.content.public.services import repin_records_imports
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
ITEM = "01a15e50-0000-7000-8000-00000000000a"
FIRST = f"{ITEM}@{'1' * 40}"
"""The records Workflow's first version: it states no purpose."""
NEXT = f"{ITEM}@{'2' * 40}"
"""Its next version, which the project offers: it imports document records."""
HOST = UserId.generate()


@dataclass(frozen=True, slots=True)
class _Library:
    """The two versions of the records Workflow, as module B's process reads give them."""

    async def open_workflow(self, reference: VersionRef) -> SimpleNamespace:
        purpose = WorkflowPurpose.IMPORT_DOCUMENT_RECORDS if str(reference) == NEXT else None
        return SimpleNamespace(purpose=purpose)

    async def latest_version(self, project: ProjectId) -> CollectionVersionRef:
        assert project == PROJECT
        return CollectionVersionRef.parse(f"{ProjectId.generate()}@{'3' * 40}")

    async def list_workflows(
        self, _version: CollectionVersionRef, *, text_filter: str | None
    ) -> SimpleNamespace:
        assert text_filter is None
        offered = SimpleNamespace(
            reference=VersionRef.parse(NEXT),
            library=LIBRARY,
            purpose=WorkflowPurpose.IMPORT_DOCUMENT_RECORDS,
        )
        return SimpleNamespace(workflows=[offered])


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


async def test_records_connections_move_and_documents_ones_stay_and_runs_keep_theirs(
    tmp_path: Path,
) -> None:
    harness = GitHostHarness(tmp_path)
    connections = harness.connections()
    records = await _connected(harness, {"register.jsonl": b'{"key": "1/1"}\n'}, FIRST)
    documents = await _connected(harness, {"letters/ortwin.txt": b"Ortwin.\n"}, FIRST)
    current = await _connected(harness, {"volume.jsonl": b'{"key": "2/1"}\n'}, NEXT)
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
            process_items=library,
            project_content=library,
            process_contracts=library,
        ),
    )

    report = await repin_records_imports(content, LIBRARY)

    assert (report.moved, report.kept_documents, report.unreadable) == (1, 1, 0)
    by_id = {c.connection_id: c for c in await connections.all_connections()}
    assert by_id[records.connection_id].workflow == NEXT
    assert by_id[documents.connection_id].workflow == FIRST, "the first version takes documents"
    assert by_id[current.connection_id].workflow == NEXT
    (kept,) = by_id[records.connection_id].requests
    assert (kept.state, kept.thread) == (UpdateRequestState.STARTED, "run-1")

    again = await repin_records_imports(content, LIBRARY)
    assert (again.moved, again.nothing_to_move) == (0, True), "a second start moves nothing"
