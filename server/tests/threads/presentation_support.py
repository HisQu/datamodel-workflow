"""Shared parts of the tests of a project's presentation of a document (F84 D-07): a
fictional world whose hosted sources may mirror a local repository, a presentation
Workflow, a second document and a fictional instance-data result. Fictional data only."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final

from dmw.content.process.tools import parse_tool
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import WorkflowPurpose
from dmw.data import InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_corpora import REGISTER_RECORDS
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.data.knowledge import fictional_facts as fictional
from tests.threads.process_support import Proposal, tool_step, use, workflow
from tests.threads.support import World, build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import ResultKey


@asynccontextmanager
async def mirroring_world(tmp_path: Path) -> AsyncIterator[World]:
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
# accepts = ["text_units"]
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


async def presentation_workflow(world: World, *paths: str) -> VersionRef:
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
                    "selector": {"kind": "source_version", "version": 1, "paths": list(paths)},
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


async def second_document(world: World) -> tuple[str, str]:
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


async def instance_data_result(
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
