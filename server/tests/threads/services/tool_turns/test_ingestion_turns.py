"""Ingesting a document as a process (processes.md P-6, P-7; Q-30, Q-81): a participant names
a file in the host's workspace; a Python tool step gets it as a `workspace_file` input; the
connector uploads the tool's corpus import with the turn's token and reports the file's
SHA-256 and the tool's environment; the server proposes the documents as a change set of
the Thread's corpus, records where they came from, and a curator's merge is the new corpus
version. A step that imports into a Thread without a corpus is refused. Fictional data only.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.corpus import ImportMode
from dmw.content.public.process import StepContent
from dmw.content.public.services import DocumentChangeKind
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.entries import HumanStepRequestedPayload, ProblemPayload
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, workflow
from tests.threads.services.tool_turns.test_tool_turns import NO_USAGE
from tests.threads.waiting import wait_for_item

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.content.public.project import ItemContent
    from dmw.threads import LoadedThread, ThreadEntry
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PYTHON_TOOL_FILE: Final = """# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb3"
# name = "convert_fictional_register"
# description = "Convert a fictional register file into corpus documents."
# runtime = "python"
# model_use = "none"
#
# [inputs.source]
# accepts = ["workspace_file"]
# required = true
#
# [outputs.corpus]
# kind = "corpus_import"
#
# [outputs.findings]
# kind = "text"
#
# [limits]
# timeout_seconds = 600
# memory_megabytes = 512
# output_megabytes = 64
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
PYTHON_RUNTIME: Final = {
    "runtime": "python",
    "runtime_version": "3.13.3",
    "sdk_version": "dmw-tool-sdk/1",
    "environment_digest": "sha256:" + "e" * 64,
}
FICTIONAL_PATH: Final = "registers/valdoria-2.txt"
FICTIONAL_SHA256: Final = "sha256:" + hashlib.sha256(b"a fictional register").hexdigest()
FICTIONAL_FILE: Final[JsonValue] = {
    "path": FICTIONAL_PATH,
    "sha256": FICTIONAL_SHA256,
    "size_bytes": 20,
}
IMPORTED_DOCUMENTS: Final = b"".join(
    compact_json_text(record).encode() + b"\n"
    for record in (
        {"key": "2/1", "text": "Gerold Erdacht cler. Sonstwo dioc.", "metadata": {"page": "1"}},
        {"key": "2/2", "text": "Hiltrud Fabula monial. Nirg.", "metadata": {"page": "2"}},
        {"key": "2/10", "text": "Odo Wendelstein presb. Irgendwo.", "metadata": {"page": "10"}},
    )
)


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _choose_step() -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Choose the register",
                "description": "",
                "instructions": "Name the fictional register file in your workspace.",
                "inputs": {},
                "response": {"kind": "workspace_file", "suffixes": [".txt"]},
            },
        }
    )


def _convert_step(tool: str) -> StepContent:
    return tool_step(
        tool,
        name="Convert the register",
        inputs={"source": {"source": "input", "input": "source"}},
        input_slots={"source": {"accepts": ["workspace_file"], "required": True}},
        propose={
            "output": "corpus",
            "as": {"kind": "corpus", "corpus": "bound", "mode": "upsert"},
            "title": "Import a fictional register",
        },
    )


async def _ingest_workflow(world: World) -> tuple[str, str, CollectionVersionRef]:
    proposal = Proposal(world)
    tool_content: ItemContent = parse_tool(PYTHON_TOOL_FILE.encode()).content
    tool = await proposal.add(tool_content)
    choose = await proposal.add(_choose_step())
    convert = await proposal.add(_convert_step(tool))
    pipeline = await proposal.add(
        workflow(
            [
                {
                    "key": "choose",
                    "step": choose,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                },
                {
                    "key": "convert",
                    "step": convert,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {"source": {"from_step": "choose", "part": "result"}},
                },
            ]
        )
    )
    return tool, pipeline, await proposal.merge()


async def _start(
    world: World, pipeline: str, version: CollectionVersionRef, *, corpus: bool = True
) -> LoadedThread:
    bindings = world.bindings.model_copy(
        update={
            "content_version": str(version),
            "subject": None,
            **({} if corpus else {"corpus_version": None}),
        }
    )
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Ingest a fictional register",
        workflow=VersionRef.parse(pipeline),
        bindings=bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _entries(world: World, loaded: LoadedThread) -> list[ThreadEntry]:
    return list(await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200))


async def _answer_with_file(world: World, loaded: LoadedThread, path: str) -> None:
    entries = await _entries(world, loaded)
    request = next(e for e in entries if isinstance(e.payload, HumanStepRequestedPayload))
    await world.threads.conversation.record_human_input(
        loaded.thread.thread_id,
        answers_entry=request.number,
        comment=None,
        choice=None,
        result=None,
        workspace_file=path,
        client_key="choose",
        actor=world.host,
    )


async def _chunks(content: bytes) -> AsyncIterator[bytes]:
    yield content[:10]
    yield content[10:]


async def _run_as_the_connector(world: World, loaded: LoadedThread) -> tuple[TurnId, str]:
    """Take the tool turn as a connector would: upload the import with the turn's token,
    then report it; the turn's ID and the token."""
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert at(start, "route") == {"kind": "tool_runtime", "runtime": "python"}
        assert at(start, "tool", "tool", "file_name") == "convert_fictional_register.py"
        assert at(start, "tool", "inputs", "source", "value") == {"path": FICTIONAL_PATH}
        assert at(start, "tool", "outputs", "corpus", "upload", "field") == "documents"
        upload = at(start, "output_upload")
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        grant = await world.upload_tokens.authenticate(str(at(upload, "token")))
        assert grant is not None
        assert grant.turn_id == turn_id

        socket.push("turn.accepted", {"turn_id": str(turn_id), "attempt": 1})
        # dispatch.py:414 sends turn.start after upload authorization is persisted.
        stored = await world.threads.tool_uploads.receive(
            turn_id=turn_id,
            connector_id=world.connector_id,
            output="corpus",
            chunks=_chunks(IMPORTED_DOCUMENTS),
        )
        assert stored.sha256 == "sha256:" + hashlib.sha256(IMPORTED_DOCUMENTS).hexdigest()
        corpus_value: JsonValue = {
            "documents": {"sha256": stored.sha256, "size_bytes": stored.size_bytes},
            "document_count": 3,
            "segmentation": None,
        }
        findings: JsonValue = "## A fictional register\n\nNo findings.\n"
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
                        "corpus": {
                            "kind": "corpus_import",
                            "value": corpus_value,
                            "digest": jcs_digest(corpus_value),
                        },
                        "findings": {
                            "kind": "text",
                            "value": findings,
                            "digest": jcs_digest(findings),
                        },
                    },
                    "usage": NO_USAGE,
                    "input_files": {"source": FICTIONAL_FILE},
                },
                "provider_contact": "none",
                "problem": None,
                "started_at": "2026-10-20T09:00:00.000Z",
                "finished_at": "2026-10-20T09:00:21.000Z",
            },
        )
        await socket.wait_for("turn.finished.ack")
        await wait_for_item(
            lambda: _entries(world, loaded),
            lambda entry: isinstance(entry.payload, ToolTurnFinishedPayload),
            "the ingestion tool turn's finish",
        )
    return turn_id, str(at(upload, "token"))


async def test_a_workspace_file_becomes_a_corpus_change_set_a_curator_merges(world: World) -> None:
    tool, pipeline, version = await _ingest_workflow(world)
    loaded = await _start(world, pipeline, version)
    await _answer_with_file(world, loaded, FICTIONAL_PATH)
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))

    turn_id, token = await _run_as_the_connector(world, loaded)

    entries = await _entries(world, loaded)
    finished = next(e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload))
    assert finished.outcome.value == "completed", finished.problem
    assert finished.runtime is not None
    assert finished.runtime.runtime == "python"
    assert finished.runtime.environment_digest == PYTHON_RUNTIME["environment_digest"]
    assert finished.input_files["source"].sha256 == FICTIONAL_SHA256
    result = next(
        e.payload.output
        for e in entries
        if isinstance(e.payload, StepOutputPayload) and e.payload.part == "result"
    )
    assert isinstance(result, ChangeSetResult)
    assert result.collection == "corpus"
    assert await world.upload_tokens.authenticate(token) is None, "revoked"
    assert not (Path(world.dmw_settings.threads.tools.upload_directory) / str(turn_id)).exists()

    change_sets = world.content.corpus_change_sets
    view = await change_sets.view(ChangeSetId.parse(result.change_set_id))
    assert view.corpus.collection_id == corpus.collection_id
    assert view.record.title == "Import: valdoria-2.txt (3 documents)"
    assert [(d.change, d.key) for d in view.documents] == [
        (DocumentChangeKind.ADDED, "2/1"),
        (DocumentChangeKind.ADDED, "2/2"),
        (DocumentChangeKind.ADDED, "2/10"),
    ], "in the source's order, not as text (`2/10` before `2/2`)"
    provenance = view.record.corpus_import
    assert provenance is not None
    assert provenance.tool == tool
    assert provenance.runtime == "python 3.13.3"
    assert provenance.environment_digest == PYTHON_RUNTIME["environment_digest"]
    assert [(s.input, s.path, s.sha256) for s in provenance.source_files] == [
        ("source", FICTIONAL_PATH, FICTIONAL_SHA256)
    ]
    assert provenance.mode is ImportMode.UPSERT
    before = await world.content.corpora.latest_version(corpus.collection_id)
    assert before.commit == corpus.commit, "nothing is imported before a curator merges"

    merged = await change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=world.host, reason="Checked."
    )
    assert merged.record.state is ChangeSetState.MERGED
    after = await world.content.corpora.latest_version(corpus.collection_id)
    assert after.commit != corpus.commit
    listing = await world.content.corpora.list_documents(after, offset=0, limit=50)
    assert {"2/1", "2/2", "2/10"} <= {entry.key for entry in listing.documents}


def _missing_corpus(entry: ThreadEntry) -> bool:
    return (
        isinstance(entry.payload, ProblemPayload)
        and entry.payload.concerns.step_key == "convert"
        and "bound to no corpus" in (entry.payload.problem.detail or "")
    )


async def test_an_import_into_a_thread_without_a_corpus_is_refused_before_it_runs(
    world: World,
) -> None:
    _, pipeline, version = await _ingest_workflow(world)
    loaded = await _start(world, pipeline, version, corpus=False)
    await _answer_with_file(world, loaded, FICTIONAL_PATH)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await wait_for_item(
            lambda: _entries(world, loaded), _missing_corpus, "convert's missing-corpus problem"
        )
        # turns/runner.py:479 returns the preparation problem instead of a dispatchable draft.
        assert not socket.of_type("turn.start")

    entries = await _entries(world, loaded)
    problems = [e.payload for e in entries if isinstance(e.payload, ProblemPayload)]
    assert [problem.concerns.step_key for problem in problems] == ["convert"]
    assert "bound to no corpus" in (problems[0].problem.detail or "")


async def test_a_workspace_file_answer_must_fit_the_step(world: World) -> None:
    _, pipeline, version = await _ingest_workflow(world)
    loaded = await _start(world, pipeline, version)
    for path in ("../outside.txt", "registers/valdoria.pdf"):
        with pytest.raises(Exception, match=r"workspace|end with"):
            await _answer_with_file(world, loaded, path)
