"""A tool renders a page for people to read (processes.md P-6, P-7; F11): a tool step reads
the project's accepted instance data (`accepted_instance_data@1`), or one document's
(`@2`, F84 D-07), by reference, the connector uploads the tool's `html_page`, and the server
keeps the page
with its output entry, listed under the model version the turn read and the document its
Thread worked on, after the turn's uploads are gone. Fictional data only.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.data import AcceptedInstanceData, AcceptedStatement
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import VersionRef
from dmw.threads import HtmlPageFilter
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.protocol.tool_turns import SOURCE_INPUTS_FEATURE, STATEMENT_UNITS_FEATURE
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, workflow
from tests.threads.services.tool_turns.test_ingestion_turns import PYTHON_RUNTIME
from tests.threads.services.tool_turns.test_tool_turns import NO_USAGE
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.content.public.project import ItemContent
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread, ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PAGE_TOOL_FILE: Final = """# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bc4"
# name = "render_fictional_page"
# description = "Render fictional accepted data as one page."
# runtime = "python"
# model_use = "none"
#
# [inputs.instance_data]
# accepts = ["text_units"]
# required = true
#
# [outputs.page]
# kind = "html_page"
#
# [limits]
# timeout_seconds = 60
# memory_megabytes = 256
# output_megabytes = 8
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///
from dmw_tool_sdk import read_request, write_result
"""
ACCEPTED: Final = AcceptedInstanceData(
    results=("0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd5#7",),
    statements=(
        AcceptedStatement(
            reference="0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd5#7/statements/1",
            n_triples='<urn:dmw:entity:p1> <http://www.w3.org/2000/01/rdf-schema#label> "Odo" .\n',
        ),
    ),
)
READS_ACCEPTED_DATA: Final = [TOOL_RUNS, SOURCE_INPUTS_FEATURE, STATEMENT_UNITS_FEATURE]
"""What a connector names to be sent accepted instance data."""
PAGE: Final = (
    "<!doctype html><title>Fictional regests</title><p>Odo Wendelstein, presb. Irgendwo</p>"
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _page_workflow(world: World, version: int = 1) -> tuple[str, CollectionVersionRef]:
    proposal = Proposal(world)
    tool_content: ItemContent = parse_tool(PAGE_TOOL_FILE.encode()).content
    tool = await proposal.add(tool_content)
    render = await proposal.add(
        tool_step(
            tool,
            name="Render the fictional page",
            inputs={
                "instance_data": {
                    "source": "selector",
                    "selector": {"kind": "accepted_instance_data", "version": version},
                }
            },
        )
    )
    pipeline = await proposal.add(
        workflow(
            [
                {
                    "key": "render",
                    "step": render,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ]
        )
    )
    return pipeline, await proposal.merge()


async def _start(
    world: World, pipeline: str, version: CollectionVersionRef, *, subject: str | None = None
) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Render fictional regests",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(
            update={"content_version": str(version), "subject": subject}
        ),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _chunks(content: bytes) -> AsyncIterator[bytes]:
    yield content


async def _run_as_the_connector(world: World, loaded: LoadedThread, page: bytes) -> None:
    async with connected(world, features=READS_ACCEPTED_DATA) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        frozen = at(start, "tool", "inputs", "instance_data", "value")
        assert at(frozen, "format") == "dmw-source-scope/1", "by reference"
        assert at(frozen, "unit_count") == len(ACCEPTED.statements)
        assert at(start, "tool", "outputs", "page", "upload", "field") == "page"
        assert at(start, "tool", "outputs", "page", "upload", "media_type") == "text/html"
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        socket.push("turn.accepted", {"turn_id": str(turn_id), "attempt": 1})
        # TurnSender._send_tool_turn awaits _output_upload before sending turn.start.
        stored = await world.threads.tool_uploads.receive(
            turn_id=turn_id, connector_id=world.connector_id, output="page", chunks=_chunks(page)
        )
        value: JsonValue = {
            "title": "Fictional regests",
            "page": {"sha256": stored.sha256, "size_bytes": stored.size_bytes},
        }
        socket.push(
            "turn.finished",
            {
                "turn_id": str(turn_id),
                "attempt": 1,
                "outcome": "completed",
                "tool_run": {
                    "runtime": PYTHON_RUNTIME,
                    "run_digest": at(start, "tool", "run_digest"),
                    "memoized": False,
                    "outputs": {
                        "page": {"kind": "html_page", "value": value, "digest": jcs_digest(value)}
                    },
                    "usage": NO_USAGE,
                    "input_files": {},
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-27T09:00:00.000Z",
                "finished_at": "2026-10-27T09:00:02.000Z",
            },
        )
        await socket.wait_for("turn.finished.ack")
        await wait_for_item(
            lambda: _entries(world, loaded),
            lambda entry: isinstance(entry.payload, ToolTurnFinishedPayload),
            "the HTML page tool turn's finish",
        )


async def _entries(world: World, loaded: LoadedThread) -> list[ThreadEntry]:
    return list(await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200))


async def test_a_rendered_page_is_kept_and_listed_at_the_model_version(world: World) -> None:
    world.knowledge.accepted = ACCEPTED
    pipeline, version = await _page_workflow(world)
    loaded = await _start(world, pipeline, version)

    await _run_as_the_connector(world, loaded, PAGE.encode())

    entries = await _entries(world, loaded)
    requested = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    (use,) = requested.versions_used.inputs
    assert use.selector_kind == "accepted_instance_data"
    assert use.references_read == ACCEPTED.results, "the run names the results it read"
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "completed", finished.problem
    output = next(e for e in entries if isinstance(e.payload, StepOutputPayload))
    assert isinstance(output.payload, StepOutputPayload)
    assert isinstance(output.payload.output, ToolValueOutput)
    assert output.payload.output.value_kind == "html_page"

    (listed,) = await world.threads.reads.html_pages(
        world.project_id, HtmlPageFilter(content_version=str(version)), limit=5
    )
    assert (listed.thread_id, listed.entry_number) == (loaded.thread.thread_id, output.number)
    assert listed.title == "Fictional regests"
    assert listed.workflow == pipeline
    assert listed.sha256 == "sha256:" + hashlib.sha256(PAGE.encode()).hexdigest()
    kept = await world.threads.reads.html_page(loaded.thread.thread_id, output.number)
    assert kept.html == PAGE, "kept after the turn's uploads were deleted"
    other = await world.threads.reads.html_pages(
        world.project_id,
        HtmlPageFilter(content_version=str(world.bindings.content_version)),
        limit=5,
    )
    assert other == [], "listed only at the model version the turn read"


async def test_pages_are_listed_by_the_workflow_and_output_that_made_them(world: World) -> None:
    """A page belongs to the view of the Workflow that made it: another Workflow's HTML page at
    the same model version is not this one's (the Regests tab, review R3)."""
    world.knowledge.accepted = ACCEPTED
    pipeline, version = await _page_workflow(world)
    loaded = await _start(world, pipeline, version)
    await _run_as_the_connector(world, loaded, PAGE.encode())
    reads = world.threads.reads

    (mine,) = await reads.html_pages(
        world.project_id,
        HtmlPageFilter(content_version=str(version), workflow=pipeline, output="page"),
        limit=1,
    )
    assert mine.thread_id == loaded.thread.thread_id
    other_workflow = f"{pipeline.split('@')[0]}@{'0' * 40}"
    assert (
        await reads.html_pages(
            world.project_id,
            HtmlPageFilter(content_version=str(version), workflow=other_workflow),
            limit=1,
        )
        == []
    )
    assert (
        await reads.html_pages(
            world.project_id, HtmlPageFilter(content_version=str(version), output="report"), limit=1
        )
        == []
    )


async def test_a_page_of_one_document_reads_its_accepted_data_and_lists_by_it(
    world: World,
) -> None:
    """`accepted_instance_data@2` reads only what was accepted on the Thread's subject
    document version, and the page is listed with that document (F84 D-07)."""
    world.knowledge.accepted = ACCEPTED
    pipeline, version = await _page_workflow(world, version=2)
    document = world.bindings.subject
    assert document is not None
    loaded = await _start(world, pipeline, version, subject=document)

    await _run_as_the_connector(world, loaded, PAGE.encode())

    assert world.knowledge.asked_documents == [VersionRef.parse(document)]
    entries = await _entries(world, loaded)
    requested = next(e.payload for e in entries if isinstance(e.payload, ToolTurnRequestedPayload))
    (use,) = requested.versions_used.inputs
    assert use.references_read == (document, *ACCEPTED.results), "the run names what it read"
    item_id = document.split("@", 1)[0]
    (listed,) = await world.threads.reads.html_pages(
        world.project_id, HtmlPageFilter(document=item_id), limit=5
    )
    assert (listed.thread_id, listed.subject) == (loaded.thread.thread_id, document)
    other_document = f"{item_id[:-1]}{'0' if item_id[-1] != '0' else '1'}"
    assert (
        await world.threads.reads.html_pages(
            world.project_id, HtmlPageFilter(document=other_document), limit=5
        )
        == []
    )


async def test_a_page_that_is_not_utf8_fails_the_turn_and_keeps_nothing(world: World) -> None:
    world.knowledge.accepted = ACCEPTED
    pipeline, version = await _page_workflow(world)
    loaded = await _start(world, pipeline, version)

    await _run_as_the_connector(world, loaded, b"\xff\xfe not UTF-8")

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert not any(isinstance(e.payload, StepOutputPayload) for e in entries)
    assert await world.threads.reads.html_pages(world.project_id, HtmlPageFilter(), limit=5) == []
