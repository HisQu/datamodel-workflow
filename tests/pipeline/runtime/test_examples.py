"""Examples come only from current, visible, accepted results in the same snapshot."""

import pytest

from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.annotation.models import AnnotationDraft, AnnotationEntity
from datamodel_workflow.annotation.parsing import validate_annotation
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.prompts import PromptMessage
from datamodel_workflow.pipeline.models import RecipeStep
from datamodel_workflow.knowledge.examples import ExampleSlot
from tests.support.knowledge import frozen_guidelines
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.runtime import pipeline_examples

from tests.support.accepted_examples import (
    SETTINGS,
    SNAPSHOT,
    Selection,
    reference,
    accepted,
    current,
    install_example_loading,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("marker", ["examples", "examples.annotations"])
async def test_annotation_result_markers_select_current_guideline_revision(
    monkeypatch, marker
):
    guidelines = []
    for label in ("OldLabel", "Person"):
        frozen = frozen_guidelines(f"#### Label: {label}\nUse exact personal names.")
        guidelines.append(
            GuidelinesContext(**{**frozen.model_dump(), "allowed_labels": (label,)})
        )
    old, current_guidelines = guidelines
    documents = [reference(name) for name in ("old", "current", "unknown")]
    rows, blobs = [], {}
    for document, consumed, versioned in zip(
        documents, (old, current_guidelines, old), (True, True, False), strict=True
    ):
        draft = AnnotationDraft(
            header=(
                AnnotationEntity(
                    type=consumed.allowed_labels[0], value="Alice", start=0, end=5
                ),
            ),
            subentries=(),
        )
        checked, report = validate_annotation(
            draft,
            header_text="Alice",
            subentry_texts=(),
            allowed_labels=consumed.allowed_labels,
        )
        assert report.valid and checked == draft
        result = REGISTRY.codec("annotations").encode("annotate", checked, report)
        row, content = accepted(document, result=result)
        if versioned:
            row["guideline_revision_sha256"] = consumed.revision_sha256
        rows.append(row)
        blobs[row["payload_sha256"]] = content
    fixture = Selection(
        rows,
        blobs,
        {document.document_id: current(document) for document in documents},
        visible={document.document_id for document in documents},
        scores={
            pipeline_examples.document_vector_id(document): 3 - index
            for index, document in enumerate(documents)
        },
    )
    fixture.value.request.step = RecipeStep(
        id="annotate",
        kind="annotate",
        messages=(PromptMessage(role="user", template="{" + marker + ":3}"),),
    )
    install_example_loading(monkeypatch, fixture)
    context = await pipeline_examples.load_example_context(
        SETTINGS, fixture.value.request, branch="main", guidelines=current_guidelines
    )
    (group,) = context["groups"]
    assert [example["document"]["document_id"] for example in group["examples"]] == [
        "current"
    ]
    assert (
        group["examples"][0]["accepted_output"]["draft"]["header"][0]["type"]
        == "Person"
    )
    assert (
        fixture.queries[0]["guideline_revision_sha256"]
        == current_guidelines.revision_sha256
    )
    assert "slot_id" not in group and "guideline_revision_sha256" not in group


@pytest.mark.asyncio
@pytest.mark.parametrize("marker", ["examples", "examples.annotations"])
@pytest.mark.parametrize("guidelines", [None, GuidelinesContext()])
@pytest.mark.parametrize("count", [0, 1])
async def test_annotation_guidelines_are_required_only_when_enabled(
    monkeypatch, marker, guidelines, count
):
    fixture = Selection([], {}, {}, visible=set(), scores={})
    fixture.value.request.step = RecipeStep(
        id="annotate",
        kind="annotate",
        messages=(
            PromptMessage(role="user", template="{" + marker + f":{count}" + "}"),
        ),
    )
    get_db = install_example_loading(monkeypatch, fixture)
    if count:
        with pytest.raises(InvalidRequest) as failure:
            await pipeline_examples.load_example_context(
                SETTINGS, fixture.value.request, branch="main", guidelines=guidelines
            )
        assert failure.value.code == "pipeline.example_guidelines_unavailable"
        get_db.assert_not_awaited()
    else:
        context = await pipeline_examples.load_example_context(
            SETTINGS, fixture.value.request, branch="main", guidelines=guidelines
        )
        assert context["groups"][0]["examples"] == []
        assert context["groups"][0]["selection_reason"] == "examples_disabled"
    assert fixture.queries == []


@pytest.mark.asyncio
async def test_ranked_examples_are_current_visible_accepted_and_scoped(monkeypatch):
    best, other, stale, hidden = (
        reference(name) for name in ("best", "other", "stale", "hidden")
    )
    rows, blobs = [], {}
    for document in (best, other, stale, hidden):
        row, content = accepted(document)
        rows.append(row)
        blobs[row["payload_sha256"]] = content
    scores = {
        pipeline_examples.document_vector_id(item): score
        for item, score in ((best, 0.9), (other, 0.5), (stale, 0.95), (hidden, 0.99))
    }
    fixture = Selection(
        rows,
        blobs,
        {
            "best": current(best),
            "other": current(other),
            "stale": current(reference("stale", "Changed")),
            "hidden": current(hidden),
        },
        visible={"best", "other", "stale"},
        scores=scores,
    )
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    group = await fixture.value.group("cqs", 2)
    assert [example.document.document_id for example in group.examples] == [
        "best",
        "other",
    ]
    assert group.selection_reason == "ranked_accepted_results"
    assert all(
        example.snapshot_sha256 == SNAPSHOT.closure_sha256 for example in group.examples
    )
    assert group.examples[0].accepted.operation_id == "op-best"
    (query,) = fixture.queries
    assert query["snapshot_sha256"] == SNAPSHOT.closure_sha256
    assert query["branch"] == "main"
    assert query["result_type"] == "cqs"
    assert query["$or"] == [{"owner_id": "owner"}, {"shared": True}]


@pytest.mark.asyncio
async def test_stored_bytes_must_match_the_acceptance_receipt(monkeypatch):
    document = reference("tampered")
    row, _ = accepted(document)
    _, other_bytes = accepted(document, "A different question?")
    fixture = Selection(
        [row],
        {row["payload_sha256"]: other_bytes},
        {"tampered": current(document)},
        visible={"tampered"},
        scores={pipeline_examples.document_vector_id(document): 1.0},
    )
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    with pytest.raises(IntegrityViolation):
        await fixture.value.group("cqs", 1)


@pytest.mark.asyncio
async def test_missing_index_and_zero_count_are_reported_not_guessed():
    fixture = Selection([], {}, {}, visible=set(), scores={})
    disabled = await fixture.value.group("cqs", 0)
    assert (disabled.examples, disabled.selection_reason) == ((), "examples_disabled")
    unindexed = await pipeline_examples._Selection(
        *(
            getattr(fixture.value, name)
            for name in ("settings", "request", "branch", "database", "access", "blobs")
        ),
        None,
    ).group("cqs", 2)
    assert (unindexed.examples, unindexed.selection_reason) == ((), "missing_index")
    assert fixture.queries == []


@pytest.mark.asyncio
async def test_equivalent_slots_share_ranking_and_filter_producer_revision(monkeypatch):
    guidelines = frozen_guidelines()
    docs = [reference(name) for name in ("best", "other", "old", "unknown")]
    rows, blobs = [], {}
    for index, document in enumerate(docs):
        row, content = accepted(document)
        if index < 2:
            row["guideline_revision_sha256"] = guidelines.revision_sha256
        elif index == 2:
            row["guideline_revision_sha256"] = "c" * 64
        rows.append(row)
        blobs[row["payload_sha256"]] = content
    fixture = Selection(
        rows,
        blobs,
        {doc.document_id: current(doc) for doc in docs},
        visible={doc.document_id for doc in docs},
        scores={
            pipeline_examples.document_vector_id(doc): 4 - index
            for index, doc in enumerate(docs)
        },
    )
    fixture.value.request.step = RecipeStep(
        id="cq",
        kind="cq_propose",
        example_slots={
            "small": ExampleSlot(result_type="cqs", max_count=1),
            "large": ExampleSlot(
                result_type="cqs",
                max_count=2,
                ontology_revision=SNAPSHOT.closure_sha256,
                guideline_revision=guidelines.revision_sha256,
            ),
            "off": ExampleSlot(result_type="cqs", max_count=0),
        },
    )
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    pins = pipeline_examples._resolved_slots(fixture.value.request, guidelines)
    groups = await pipeline_examples._groups(
        fixture.value, {"small": 1, "large": 2, "off": 0}, pins
    )
    assert len(fixture.queries) == 1
    assert fixture.rank_counts == [2]
    assert fixture.queries[0]["guideline_revision_sha256"] == guidelines.revision_sha256
    assert [len(group["examples"]) for group in groups] == [1, 2, 0]
    assert [group["slot_id"] for group in groups] == ["small", "large", "off"]
    assert groups[0]["examples"][0] == groups[1]["examples"][0]
    assert groups[2]["selection_reason"] == "examples_disabled"
    for group in groups:
        assert group["ontology_revision_sha256"] == SNAPSHOT.closure_sha256
        assert group["guideline_revision_sha256"] == guidelines.revision_sha256
        for example in group["examples"]:
            assert (
                example["accepted"]["guideline_revision_sha256"]
                == guidelines.revision_sha256
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "rule,guidelines,code",
    [
        (
            ExampleSlot(result_type="cqs", max_count=1, ontology_revision="c" * 64),
            frozen_guidelines(),
            "pipeline.example_ontology_revision",
        ),
        (
            ExampleSlot(result_type="cqs", max_count=1, guideline_revision="c" * 64),
            frozen_guidelines(),
            "pipeline.example_guideline_revision",
        ),
        (
            ExampleSlot(result_type="cqs", max_count=1),
            None,
            "pipeline.example_guidelines_unavailable",
        ),
    ],
)
async def test_unavailable_or_mismatched_slot_revisions_fail_before_database(
    rule, guidelines, code
):
    fixture = Selection([], {}, {}, visible=set(), scores={})
    fixture.value.request.step = RecipeStep(
        id="cq",
        kind="cq_propose",
        example_slots={"chosen": rule},
        messages=(PromptMessage(role="user", template="{examples.chosen}"),),
    )
    with pytest.raises(InvalidRequest) as failure:
        await pipeline_examples.load_example_context(
            SETTINGS, fixture.value.request, branch="main", guidelines=guidelines
        )
    assert failure.value.code == code
    assert fixture.queries == []


def test_named_and_default_markers_keep_their_own_counts_and_global_bound():
    fixture = Selection([], {}, {}, visible=set(), scores={})
    fixture.value.request.step = RecipeStep(
        id="cq",
        kind="cq_propose",
        example_slots={"chosen": ExampleSlot(result_type="cqs", max_count=2)},
        messages=(
            PromptMessage(role="user", template="{examples.chosen} {examples.cqs:1}"),
        ),
    )
    assert pipeline_examples._requested_counts(
        SETTINGS, fixture.value.request, None
    ) == {"chosen": 2, "cqs": 1}
    fixture.value.request.step = fixture.value.request.step.model_copy(
        update={
            "messages": (PromptMessage(role="user", template="{examples.chosen:1}"),)
        }
    )
    with pytest.raises(InvalidRequest) as failure:
        pipeline_examples._requested_counts(SETTINGS, fixture.value.request, None)
    assert failure.value.code == "recipe.example_slot_count"


@pytest.mark.asyncio
@pytest.mark.parametrize("result_type", ["cqs", "model"])
async def test_default_group_preserves_shape_and_does_not_require_guidelines(
    monkeypatch, result_type
):
    fixture = Selection([], {}, {}, visible=set(), scores={})
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    groups = await pipeline_examples._groups(fixture.value, {result_type: 1}, {})
    assert "slot_id" not in groups[0]
    assert "rule" not in groups[0]
    assert "ontology_revision_sha256" not in groups[0]
    assert "guideline_revision_sha256" not in groups[0]
    assert "guideline_revision_sha256" not in fixture.queries[0]
