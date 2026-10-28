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
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import WorkflowPurpose
from dmw.data import InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_corpora import REGISTER_RECORDS
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.data.knowledge import fictional_facts as fictional
from tests.threads.hub_support import connected
from tests.threads.knowledge_recording.test_result_acceptance import (
    _accept_workflow,
    _answer,
    _waiting_request,
)
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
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


async def _second_document(world: World) -> tuple[str, str]:
    """A second fictional entry imported into the World's corpus: the new corpus version and
    the entry's document version."""
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    imported = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS[1:2], mode=ImportMode.UPSERT, segmentation=None
        ),
        expected_version=corpus.commit,
        actor=world.host,
    )
    second = await world.content.corpora.open_document_in_version(
        imported.version, imported.added_item_ids[0]
    )
    return str(imported.version), str(second.reference)


async def _instance_data_result(
    world: World, corpus_version: str, documents: list[str]
) -> ResultKey:
    """A fictional instance-data result of a run on the World's corpus, with one statement on
    each of `documents` (a selection's result names them all)."""
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional extraction",
        workflow=world.workflow,
        bindings=world.bindings.model_copy(update={"corpus_version": corpus_version}),
        settings=world.settings(),
        actor=world.host,
        client_key="extract",
    )
    facts = fictional.agent_facts(output_entry=7)
    facts = facts.model_copy(
        update={
            "project_id": str(world.project_id),
            "thread_id": str(started.thread.thread_id),
            "document": documents[0],
            "documents": tuple(sorted(documents)),
            "label_list": None,
            "annotations": (),
            "labels": (),
            "generation": facts.generation.model_copy(update={"step_key": "annotate"}),
            "instance_data": InstanceDataFacts(
                model=str(world.bindings.content_version),
                statements=tuple(
                    RecordedStatement(
                        triples=(f'<urn:dmw:entity:e{n}> <http://example.invalid/name> "E{n}" .',),
                        evidence=(
                            RecordedEvidence(
                                segment=f"{document}#entry.1", start=0, end=3, quote="Odo"
                            ),
                        ),
                        note="",
                    )
                    for n, document in enumerate(documents)
                ),
            ),
        }
    )
    world.knowledge.recorded.append(facts)
    return facts.key


async def test_an_acceptance_presents_each_of_its_documents_again(
    world: World, tmp_path: Path
) -> None:
    """Review S1, S4: a run for each document the result names, on the curator's online
    connector."""
    _upstream, version = await source(world, tmp_path)
    presents = await _presentation(world, "README.md")
    await _accept_workflow(world)
    corpus_version, second = await _second_document(world)
    first = world.bindings.subject
    assert first is not None
    curator = world.host
    world.curation.curators.add(curator)
    result = await _instance_data_result(world, corpus_version, [first, second])
    step = await world.threads.knowledge.acceptance_threads.ensure(result, curator)
    request = await _waiting_request(world, step)

    async with connected(world, features=[TOOL_RUNS]):
        await _answer(world, step, request, choice="accept", actor=curator, key="accept")

    listed = await world.threads.reads.list_threads(world.project_id, limit=50)
    started = {
        thread.subject: await world.threads.runner.load(ThreadId.parse(thread.thread_id))
        for thread in listed
        if thread.subject in {first, second} and thread.title != "A fictional extraction"
    }
    assert set(started) == {first, second}, "one run for each document the result names"
    for loaded in started.values():
        assert loaded.thread.workflow == str(presents)
        assert loaded.view.bindings.source_version == str(version)
        assert loaded.view.bindings.corpus_version == corpus_version
        assert loaded.thread.attached_connector == world.connector_id, "on the curator's PC"
