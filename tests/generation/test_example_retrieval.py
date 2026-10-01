"""WP6 accepted-only retrieval and one bounded accepted-record batch."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.generation.examples import ExampleSelectionRequest

from dataclasses import dataclass

import pytest
from embedding.document_index import write_index
from datamodel_workflow.generation.example_index import index_document
from datamodel_workflow.runtime.inputs import source_document

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.examples import (
    document_vector_id,
    load_document_index,
    select_examples,
)
from datamodel_workflow.generation.engine import validate_annotation_example
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.acceptance import AcceptanceService
from tests.support.examples import SNAPSHOT, AcceptedExamplesStore, annotation_record
from tests.support.threads import accepted_scope, command, create_reviewable

pytest_plugins = ("tests.support.mongo",)


def doc(identifier: str, text: str):
    return document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id=identifier,
        revision="v1",
        text=text,
    )


@dataclass(frozen=True)
class Hit:
    document_id: str
    score: float


@dataclass(frozen=True)
class Result:
    hits: tuple[Hit, ...]
    reason: str | None = None


class Ranker:
    def __init__(self, hits: tuple[Hit, ...], reason: str | None = None):
        self.hits = hits
        self.reason = reason
        self.calls = []

    def similar(self, query_id, query_text_sha256, eligible, limit):
        self.calls.append((query_id, query_text_sha256, eligible, limit))
        return Result(self.hits, self.reason)


@pytest.mark.asyncio
async def test_one_rank_and_one_bounded_batch_after_exact_authorized_intersection():
    query, accepted, superseded, unrelated = (
        doc("q", "query"),
        doc("a", "accepted"),
        doc("a", "old text"),
        doc("x", "other"),
    )
    ranker = Ranker(
        (
            Hit(document_vector_id(accepted), 0.9),
            Hit(document_vector_id(unrelated), 1.0),
        )
    )
    store = AcceptedExamplesStore(
        [accepted, superseded, unrelated], {"a": annotation_record("Person")}
    )

    async def text_loader(document):
        return "accepted"

    result = await select_examples(
        accepted=store,
        ranker=ranker,
        text_loader=text_loader,
        current_documents=(query, accepted),
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
            max_examples=1,
        ),
    )
    assert len(ranker.calls) == len(store.batch_calls) == 1
    assert ranker.calls[0][2] == {document_vector_id(accepted): accepted.text_sha256}
    assert len(store.batch_calls[0]) == 1
    assert result.reason is None
    assert result.examples[0].source_text == "accepted"
    assert result.examples[0].accepted_output == annotation_record("Person")["content"]
    assert result.examples[0].document == accepted


@pytest.mark.asyncio
async def test_model_examples_batch_check_historical_evidence_and_omit_only_hidden_candidates():
    query, first, second = (
        doc("q", "query"),
        doc("a", "accepted a"),
        doc("b", "accepted b"),
    )
    historical = doc("history", "older material")
    hidden = doc("hidden", "excluded material")
    output = {
        "explanation": "Model petitions.",
        "tbox": "<urn:Petition> a <urn:Class> .",
        "abox": "<urn:alice> a <urn:Petition> .",
    }

    def model_record(evidence):
        value = annotation_record("Person")
        value["content"] = output
        value["provenance"]["evidence_documents"] = [
            ref.model_dump(mode="json") for ref in evidence
        ]
        return value

    store = AcceptedExamplesStore(
        [first, second],
        {"a": model_record((first, historical)), "b": model_record((second, hidden))},
    )
    ranker = Ranker(
        (Hit(document_vector_id(first), 0.9), Hit(document_vector_id(second), 0.8))
    )
    checks = []

    async def current(references):
        return {
            reference: {first: "accepted a", second: "accepted b"}[reference]
            for reference in references
        }

    async def visible(references):
        checks.append(tuple(references))
        return {historical}

    chosen = await select_examples(
        accepted=store,
        ranker=ranker,
        current_loader=current,
        check_evidence=visible,
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="datamodel",
            snapshot_sha256=SNAPSHOT,
            max_examples=2,
        ),
    )
    assert checks == [(historical, hidden)]
    assert [example.document for example in chosen.examples] == [first]
    assert chosen.examples[0].evidence_documents == (historical,)
    assert chosen.examples[0].accepted_output == output
    assert "evidence unavailable" in chosen.warnings[0]


@pytest.mark.asyncio
async def test_clean_start_missing_index_and_missing_query_vector_are_visible():
    query, accepted = doc("q", "query"), doc("a", "accepted")

    async def text_loader(document):
        raise AssertionError("No selected example may load source text")

    empty = await select_examples(
        accepted=AcceptedExamplesStore([], {}),
        ranker=None,
        text_loader=text_loader,
        current_documents=(query,),
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
        ),
    )
    assert empty.examples == () and empty.reason == "no_accepted_examples"
    missing = await select_examples(
        accepted=AcceptedExamplesStore([accepted], {}),
        ranker=None,
        text_loader=text_loader,
        current_documents=(query, accepted),
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
        ),
    )
    assert missing.reason == "missing_index"
    ranker = Ranker((), "missing_query_vector")
    no_vector = await select_examples(
        accepted=AcceptedExamplesStore([accepted], {}),
        ranker=ranker,
        text_loader=text_loader,
        current_documents=(query, accepted),
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
        ),
    )
    assert no_vector.reason == "missing_query_vector"


@pytest.mark.asyncio
async def test_late_accepted_or_source_revision_change_is_omitted():
    query, accepted = doc("q", "query"), doc("a", "accepted")
    ranker = Ranker((Hit(document_vector_id(accepted), 0.8),))

    async def wrong_text(document):
        return "changed"

    result = await select_examples(
        accepted=AcceptedExamplesStore([accepted], {"a": annotation_record("Person")}),
        ranker=ranker,
        text_loader=wrong_text,
        current_documents=(query, accepted),
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
        ),
    )
    assert result.examples == () and result.reason == "selected_examples_unavailable"
    assert "source text revision changed" in result.warnings[0]


@pytest.mark.asyncio
async def test_new_selection_requires_accepted_slot_and_producer_revision():
    query, candidate = doc("q", "query"), doc("a", "accepted")
    incomplete = annotation_record("Person")
    incomplete.pop("revision")

    async def text_loader(document):
        return "accepted"

    selected = await select_examples(
        accepted=AcceptedExamplesStore([candidate], {"a": incomplete}),
        ranker=Ranker((Hit(document_vector_id(candidate), 0.8),)),
        current_documents=(query, candidate),
        text_loader=text_loader,
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
        ),
    )
    assert selected.examples == ()
    assert selected.reason == "selected_examples_unavailable"
    assert "accepted example incompatible: a" in selected.warnings[0]


@pytest.mark.asyncio
async def test_batch_current_loader_sees_one_accepted_eligibility_snapshot():
    query, candidate = doc("q", "query"), doc("a", "accepted")
    accepted = AcceptedExamplesStore([candidate], {"a": annotation_record("Person")})
    ranker = Ranker((Hit(document_vector_id(candidate), 0.8),))
    loaded = []

    async def current_loader(references):
        loaded.append(tuple(references))
        return {candidate: "accepted"}

    selection = await select_examples(
        accepted=accepted,
        ranker=ranker,
        current_loader=current_loader,
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
        ),
    )
    assert accepted.eligibility_calls == 1
    assert loaded == [(candidate,)]
    assert selection.examples[0].source_text == "accepted"


@pytest.mark.asyncio
async def test_real_index_filters_stale_vectors_before_deterministic_selection(
    tmp_path,
):
    query = doc("q", "query")
    stale = doc("near", "new text")
    indexed_stale = doc("near", "old text")
    first = doc("a", "accepted a")
    second = doc("b", "accepted b")
    documents = (query, indexed_stale, first, second)
    ids = {document.document_id: document_vector_id(document) for document in documents}
    references = {
        ids[document.document_id]: index_document(
            source_document(document, (text,))
        ).reference()
        for document, text in zip(
            documents, ("query", "old text", "accepted a", "accepted b"), strict=True
        )
    }
    revision = write_index(
        tmp_path / "vectors.json",
        model_id="offline",
        model_version="1",
        preprocessing_version="plain",
        dimension=2,
        text_hashes={
            ids["q"]: query.text_sha256,
            ids["near"]: indexed_stale.text_sha256,
            ids["a"]: first.text_sha256,
            ids["b"]: second.text_sha256,
        },
        vectors={
            ids["q"]: (1.0, 0.0),
            ids["near"]: (1.0, 0.0),
            ids["a"]: (0.8, 0.6),
            ids["b"]: (0.8, -0.6),
        },
        references=references,
    )
    ranker = load_document_index(tmp_path / "vectors.json", revision)
    store = AcceptedExamplesStore(
        [second, stale, first],
        {
            "a": annotation_record("A", text="accepted a"),
            "b": annotation_record("B", text="accepted b"),
        },
    )
    texts = {first: "accepted a", second: "accepted b", stale: "new text"}

    async def current_loader(references):
        assert set(references) == {first, second, stale}
        return texts

    selected = await select_examples(
        accepted=store,
        ranker=ranker,
        current_loader=current_loader,
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
            max_examples=2,
        ),
    )
    assert [example.document for example in selected.examples] == sorted(
        (first, second),
        key=document_vector_id,
    )
    assert len(store.batch_calls) == 1


@pytest.mark.asyncio
async def test_selected_acceptance_revision_and_incompatible_output_are_frozen():
    query, first, second = doc("q", "query"), doc("a", "Alice"), doc("b", "Bob")
    ranker = Ranker(
        (
            Hit(document_vector_id(first), 0.9),
            Hit(document_vector_id(second), 0.8),
        )
    )

    def accepted_record(value: str, label: str, revision: int):
        return {
            "revision": revision,
            "content": {
                "section_spans": [[0, len(value)]],
                "draft": {
                    "header": [
                        {
                            "type": label,
                            "value": value,
                            "start": 0,
                            "end": len(value),
                        }
                    ],
                    "subentries": [],
                },
                "report": {"valid": True, "issues": []},
            },
            "provenance": {
                "snapshot": {"closure_sha256": SNAPSHOT},
                "thread_id": "thread",
                "attempt_id": "attempt",
                "draft_item_id": "draft",
                "draft_revision": 3,
                "operation_id": "accept",
            },
        }

    async def current_loader(references):
        return {first: "Alice", second: "Bob"}

    selected = await select_examples(
        accepted=AcceptedExamplesStore(
            [first, second],
            {
                "a": accepted_record("Alice", "Person", 2),
                "b": accepted_record("Bob", "Place", 1),
            },
        ),
        ranker=ranker,
        current_loader=current_loader,
        validate_example=lambda example: validate_annotation_example(
            example, ("Person",)
        ),
        request=ExampleSelectionRequest(
            query=query,
            query_text="query",
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT,
            max_examples=2,
        ),
    )
    assert selected.requested_count == 2
    assert len(selected.examples) == 1
    assert selected.examples[0].document == first
    assert selected.examples[0].accepted is not None
    assert selected.examples[0].accepted.revision == 2
    assert selected.examples[0].accepted.operation_id == "accept"
    assert "accepted example incompatible: b" in selected.warnings[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_accepted_many_preserves_order_missing_and_acceptance_visibility(
    disposable_mongo,
):
    service = AcceptanceService(disposable_mongo, bounded_executor=run_bounded)
    _scope, first, _ = await create_reviewable(service.repository)
    await service.accept(command("t1", first, operation_id="accept-1"))
    missing = doc("missing", "none")
    scopes = [accepted_scope(missing), accepted_scope(first), accepted_scope(first)]
    records = await service.accepted_many(scopes)
    assert records[0] is None
    assert (
        records[1] == records[2] == await service.accepted_only(accepted_scope(first))
    )
    content = records[1]["content"]
    assert set(content) == {"draft", "report", "section_spans"}
    assert content["draft"]["header"] == [
        {"type": "Person", "value": "one", "start": 0, "end": 3},
    ]
    assert content["report"]["valid"] is True
    assert content["section_spans"] == [[0, 3]]
    with pytest.raises(InvalidRequest) as error:
        await service.accepted_many([accepted_scope(first)] * 101)
    assert error.value.code == "thread.acceptance.batch_limit"
