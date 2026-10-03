"""Frozen selection explains index gaps and preserves accepted annotation identity."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from datamodel_workflow.knowledge.examples import ExampleSlot
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.generation.prompts import PromptMessage
from datamodel_workflow.pipeline.context import ContextRequest
from datamodel_workflow.pipeline.models import RecipeStep
from datamodel_workflow.runtime import pipeline_examples
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.inputs import source_document
from datamodel_workflow.runtime.pipeline_acceptance import PipelineAcceptance
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from tests.pipeline.fixtures import Database, prepared, scripted_service
from tests.support.accepted_examples import (
    SETTINGS,
    SNAPSHOT,
    SCOPE,
    Selection,
    accepted,
    current,
    reference,
)
from tests.support.knowledge import frozen_guidelines
from tests.support.pipeline_access import Access
from tests.support.pipeline_recording import execute_recorded


@pytest.mark.asyncio
@pytest.mark.parametrize("named", [False, True])
async def test_zero_examples_freeze_disabled_groups_without_database_or_index(
    monkeypatch, named
):
    from MongoDBAPI import database_connector

    database = AsyncMock(side_effect=AssertionError("zero examples need no database"))
    ranker = AsyncMock(side_effect=AssertionError("zero examples need no index"))
    monkeypatch.setattr(database_connector, "get_db", database)
    monkeypatch.setattr(pipeline_examples, "_ranker", ranker)
    alias = "disabled" if named else "annotations"
    request = ContextRequest(
        RecipeStep(
            id="annotate",
            kind="annotate",
            messages=(PromptMessage(role="user", template=f"{{examples.{alias}}}"),),
            example_slots={alias: ExampleSlot(result_type="annotations", max_count=0)}
            if named
            else {},
        ),
        (source_document(reference("query"), ("Alice",)),),
        SCOPE,
        SNAPSHOT,
        {},
    )
    guidelines = frozen_guidelines()
    value = await pipeline_examples.load_example_context(
        SETTINGS,
        request,
        branch="main",
        context_choice=WorkflowContextChoice(example_count=0),
        guidelines=guidelines,
    )
    group = value["groups"][0]
    assert group["result_type"] == "annotations"
    assert group["requested_count"] == 0
    assert group["examples"] == []
    assert group["selection_reason"] == "examples_disabled"
    assert group["selection_warnings"] == []
    if named:
        assert group["slot_id"] == alias
        assert group["ontology_revision_sha256"] == SNAPSHOT.closure_sha256
        assert group["guideline_revision_sha256"] == guidelines.revision_sha256
        changed = request.step.model_copy(
            update={
                "example_slots": {
                    alias: ExampleSlot(
                        result_type="annotations",
                        max_count=0,
                        guideline_revision="a" * 64,
                    )
                }
            }
        )
        with pytest.raises(InvalidRequest) as rejected:
            await pipeline_examples.load_example_context(
                SETTINGS,
                ContextRequest(changed, request.documents, SCOPE, SNAPSHOT, {}),
                branch="main",
                guidelines=guidelines,
            )
        assert rejected.value.code == "pipeline.example_guideline_revision"
    database.assert_not_awaited()
    ranker.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reasons,has_hit,expected",
    [
        (("missing_query_vector",), False, "missing_query_vector"),
        (("no_candidate_vectors",), False, "no_candidate_vectors"),
        (
            ("missing_query_vector", "no_candidate_vectors"),
            False,
            "missing_query_vector, no_candidate_vectors",
        ),
        (("missing_query_vector", None), True, "ranked_accepted_results"),
    ],
)
async def test_index_gaps_remain_truthful_for_each_query(
    monkeypatch, reasons, has_hit, expected
):
    document = reference("accepted")
    row, content = accepted(document)
    fixture = Selection(
        [row],
        {row["payload_sha256"]: content},
        {document.document_id: current(document)},
        visible={document.document_id},
        scores={},
    )
    queries = tuple(reference(f"query-{index}") for index in range(len(reasons)))
    fixture.value.request.documents = tuple(
        source_document(query, ("Alice",)) for query in queries
    )
    replies = iter(reasons)

    def similar(*args):
        reason = next(replies)
        return SimpleNamespace(
            reason=reason,
            hits=(
                (
                    SimpleNamespace(
                        document_id=pipeline_examples.document_vector_id(document),
                        score=1.0,
                    ),
                )
                if reason is None
                else ()
            ),
        )

    monkeypatch.setattr(fixture.value.ranker, "similar", similar)
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    group = await fixture.value.group("cqs", 1)
    assert bool(group.examples) == has_hit
    assert group.selection_reason == expected
    assert group.selection_warnings == tuple(
        f"{pipeline_examples.document_vector_id(query)}: {reason}"
        for query, reason in zip(queries, reasons, strict=True)
        if reason is not None
    )
    assert group.model_dump(mode="json")["selection_reason"] == expected


@pytest.mark.asyncio
async def test_disabled_equivalent_slot_has_no_other_slots_ranking_warnings(
    monkeypatch,
):
    document = reference("accepted")
    row, content = accepted(document)
    row["guideline_revision_sha256"] = "a" * 64
    fixture = Selection(
        [row],
        {row["payload_sha256"]: content},
        {document.document_id: current(document)},
        visible={document.document_id},
        scores={},
    )
    fixture.value.request.step = RecipeStep(
        id="cq",
        kind="cq_propose",
        example_slots={
            "on": ExampleSlot(result_type="cqs", max_count=1),
            "off": ExampleSlot(result_type="cqs", max_count=0),
        },
    )
    monkeypatch.setattr(
        fixture.value.ranker,
        "similar",
        lambda *_: SimpleNamespace(hits=(), reason="missing_query_vector"),
    )
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    on, off = await pipeline_examples._groups(
        fixture.value, {"on": 1, "off": 0}, {"on": "a" * 64, "off": "a" * 64}
    )
    assert on["selection_reason"] == "missing_query_vector"
    assert on["selection_warnings"]
    assert off["selection_reason"] == "examples_disabled"
    assert off["selection_warnings"] == []


@pytest.mark.asyncio
async def test_produced_accepted_annotations_keep_their_consumed_guideline(monkeypatch):
    """Production runner/origin/acceptance, with only persistence and I/O mocked."""
    guidelines = frozen_guidelines()
    different = frozen_guidelines("#### Label: Person\nA different reviewed policy.")
    database = Database()
    database.client = MagicMock()
    session = database.client.start_session.return_value.__aenter__.return_value
    session.start_transaction = AsyncMock(return_value=MagicMock())
    rows, blobs = [], {}
    documents = [reference("accepted"), reference("wrong-guideline")]
    for document, consumed in zip(documents, (guidelines, different), strict=True):
        frozen = await prepared(
            REGISTRY,
            name="annotation",
            scope=SCOPE,
            documents=(source_document(document, ("Alice",)),),
            extra_context={"guidelines": consumed},
        )
        async with scripted_service(
            ['Header:\nEntities: [Person: "Alice"]\nSubentries:']
        ) as service:
            outcome, runtime, thread = await execute_recorded(
                frozen,
                StepServices(run_bounded),
                database=database,
                execution=build_provider_execution(service),
            )
        assert outcome.status == "paused"
        checkpoint = outcome.checkpoints[0]
        target = checkpoint.result
        assert target.reference.origin is not None and target.report.valid
        accept = PipelineAcceptance(
            database,
            frozen,
            branch="main",
            thread_id=thread.thread_id,
            access=Access(database),
        )
        accept.accepted.replace_one = AsyncMock(
            return_value=SimpleNamespace(matched_count=1)
        )
        await accept(target, "owner", f"accept-{document.document_id}")
        row = accept.accepted.replace_one.call_args.args[1]
        assert row["guideline_revision_sha256"] == consumed.revision_sha256
        rows.append(row)
        blobs[row["payload_sha256"]] = await runtime.store.blobs.get_blob(
            row["payload_sha256"]
        )
    fixture = Selection(
        rows,
        blobs,
        {document.document_id: current(document) for document in documents},
        visible={document.document_id for document in documents},
        scores={
            pipeline_examples.document_vector_id(document): index + 1
            for index, document in enumerate(documents)
        },
    )
    fixture.value.request.snapshot = frozen.snapshot
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    group = await fixture.value.group("annotations", 2, guidelines.revision_sha256)
    assert [example.document for example in group.examples] == [documents[0]]
    assert (
        group.examples[0].accepted.guideline_revision_sha256
        == guidelines.revision_sha256
    )
    assert group.examples[0].accepted.reference.origin is not None
