"""Spec: a project's presentation of one document (F84 K-07, D-07, D-15). Documents starts a
run of the Workflow that presents documents about one document version, bound to the
project's hosted source that holds what the Workflow reads; the same key gives the same
Thread. A curator's acceptance of instance data starts the presentation of its document, so
the page shows what was accepted. MongoDB and real Git; fictional data and people only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import WorkflowPurpose
from dmw.data import InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.data.knowledge import fictional_facts as fictional
from tests.threads.knowledge_recording.test_result_acceptance import (
    _accept_workflow,
    _answer,
    _thread,
    _waiting_request,
)
from tests.threads.process_support import Proposal, tool_step, use, workflow
from tests.threads.source_update_support import source
from tests.threads.support import World, build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import ResultKey

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def world(tmp_path: Path) -> AsyncIterator[World]:
    """The fictional world, whose hosted sources may mirror a local repository."""
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml()
        + "\n[content.hosting]\nallow_local_mirrors = true\n",
    )
    async with mongo_test_connection(settings) as connection:
        built = await build_world(settings, connection)
        try:
            yield built
        finally:
            await built.threads.shut_down()
            await built.check_engine.stop()


CURATOR: Final = UserId.generate()
PRESENTATION_TOOL: Final = """# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bc9"
# name = "present_fictional_document"
# description = "Present one fictional document with what was accepted on it."
# runtime = "python"
# model_use = "none"
#
# [inputs.statements]
# accepts = ["text"]
# required = true
#
# [inputs.viewer]
# accepts = ["source_version"]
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


async def _presentation(world: World, path: str) -> VersionRef:
    proposal = Proposal(world)
    tool = await proposal.add(parse_tool(PRESENTATION_TOOL.encode()).content)
    render = await proposal.add(
        tool_step(
            tool,
            name="Present the fictional document",
            inputs={
                "statements": {
                    "source": "selector",
                    "selector": {"kind": "accepted_instance_data", "version": 2},
                },
                "viewer": {
                    "source": "selector",
                    "selector": {"kind": "source_version", "version": 1, "paths": [path]},
                },
            },
        )
    )
    presents = workflow([use("render", render)]).model_copy(
        update={"purpose": WorkflowPurpose.PRESENT_DOCUMENTS}
    )
    reference = VersionRef.parse(await proposal.add(presents))
    await proposal.merge()
    return reference


async def test_documents_starts_a_presentation_bound_to_the_source_it_reads(
    world: World, tmp_path: Path
) -> None:
    _upstream, version = await source(world, tmp_path)
    presents = await _presentation(world, "README.md")
    bindings = world.bindings
    assert bindings.corpus_version is not None
    assert bindings.subject is not None
    presentations = world.threads.knowledge.presentations

    # Documents names the document version only; its corpus's latest version holds it.
    started = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=bindings.subject,
        actor=world.host,
        client_key="render-1",
    )
    again = await presentations.start(
        world.project_id,
        corpus_version=None,
        subject=bindings.subject,
        actor=world.host,
        client_key="render-1",
    )

    assert again == started, "the same key gives the same Thread"
    loaded = await world.threads.runner.load(started)
    assert loaded.thread.workflow == str(presents)
    assert loaded.view.bindings.corpus_version == bindings.corpus_version
    assert loaded.view.bindings.subject == bindings.subject
    assert loaded.view.bindings.source_version == str(version)


async def test_no_source_holding_what_it_reads_starts_nothing(world: World, tmp_path: Path) -> None:
    await source(world, tmp_path)
    await _presentation(world, "src/viewer.py")
    bindings = world.bindings
    assert bindings.corpus_version is not None
    assert bindings.subject is not None

    with pytest.raises(DmwError) as refused:
        await world.threads.knowledge.presentations.start(
            world.project_id,
            corpus_version=bindings.corpus_version,
            subject=bindings.subject,
            actor=world.host,
            client_key="render-2",
        )

    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def _instance_data_result(world: World) -> ResultKey:
    """A fictional instance-data result of a run on the World's subject document."""
    subject = world.bindings.subject
    assert subject is not None
    facts = fictional.agent_facts(output_entry=7)
    facts = facts.model_copy(
        update={
            "project_id": str(world.project_id),
            "thread_id": await _thread(world, world.workflow),
            "document": subject,
            "label_list": None,
            "annotations": (),
            "labels": (),
            "generation": facts.generation.model_copy(update={"step_key": "annotate"}),
            "instance_data": InstanceDataFacts(
                model=str(world.bindings.content_version),
                statements=(
                    RecordedStatement(
                        triples=('<urn:dmw:entity:odo> <http://example.invalid/name> "Odo" .',),
                        evidence=(
                            RecordedEvidence(
                                segment=f"{subject}#entry.1", start=0, end=3, quote="Odo"
                            ),
                        ),
                        note="",
                    ),
                ),
            ),
        }
    )
    world.knowledge.recorded.append(facts)
    return facts.key


async def test_an_acceptance_presents_its_document_again(world: World, tmp_path: Path) -> None:
    _upstream, version = await source(world, tmp_path)
    presents = await _presentation(world, "README.md")
    await _accept_workflow(world)
    world.curation.curators.add(CURATOR)
    result = await _instance_data_result(world)
    step = await world.threads.knowledge.acceptance_threads.ensure(result, CURATOR)
    request = await _waiting_request(world, step)

    await _answer(world, step, request, choice="accept", actor=CURATOR, key="accept")

    listed = await world.threads.reads.list_threads(world.project_id, limit=50)
    (started,) = [
        thread
        for thread in listed
        if thread.host == str(CURATOR) and thread.subject == world.bindings.subject
    ]
    loaded = await world.threads.runner.load(ThreadId.parse(started.thread_id))
    assert loaded.thread.workflow == str(presents), "the curator who accepted runs it"
    assert loaded.view.bindings.source_version == str(version)
