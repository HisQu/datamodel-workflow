"""Pure CQ request and transformation rules for ordered source collections."""

from __future__ import annotations

from datamodel_workflow.errors import IntegrityViolation, InvalidRequest

import json

import pytest
from pydantic import ValidationError

from datamodel_workflow.threads.cq.contracts import (
    CQDecisionRequest,
    decision_sources,
)
from datamodel_workflow.threads.cq.transform import transform_questions
from datamodel_workflow.threads.context_models import CQQuestionCollection
from tests.support.modelling import cq_question


def selection(item_id: str, *question_ids: str) -> dict[str, object]:
    return {
        "source": {"kind": "decision", "item_id": item_id},
        "source_question_ids": list(question_ids),
    }


def request(
    action: str,
    selections: list[dict[str, object]],
    results: list[dict[str, str]],
) -> CQDecisionRequest:
    return CQDecisionRequest.model_validate(
        {
            "operation_id": "decision-op",
            "source_selections": selections,
            "action": action,
            "results": results,
            "reason": "Compare the source meanings.",
        }
    )


def collection(*ids: str, unresolved: list[str] | None = None) -> CQQuestionCollection:
    return CQQuestionCollection.model_validate_json(json.dumps({
        "questions": [cq_question(identifier, f"{identifier}?") for identifier in ids],
        "unresolved": unresolved or [],
    }))


def test_single_source_transform_preserves_untouched_order_and_qualified_links() -> (
    None
):
    source = collection("a", "b", "c", "d", unresolved=["An open question"])
    result, links = transform_questions(
        [source],
        request(
            "merge",
            [selection("prior", "b", "c")],
            [cq_question("bc", "B and C?")],
        ),
    )
    assert [item.id for item in result.questions] == ["a", "bc", "d"]
    assert list(result.unresolved) == ["An open question"]
    assert [link.model_dump(mode="json") for link in links] == [
        {
            "source_selection_index": 0,
            "source_question_id": "b",
            "result_question_id": "bc",
        },
        {
            "source_selection_index": 0,
            "source_question_id": "c",
            "result_question_id": "bc",
        },
    ]
    split, links = transform_questions(
        [source],
        request(
            "split",
            [selection("prior", "b")],
            [cq_question("b1", "B1?"), cq_question("b2", "B2?")],
        ),
    )
    assert [item.id for item in split.questions] == ["a", "b1", "b2", "c", "d"]
    assert [link.source_selection_index for link in links] == [0, 0]
    deferred, links = transform_questions(
        [source],
        request(
            "defer",
            [selection("prior", "a", "b", "c", "d")],
            [],
        ),
    )
    assert deferred.questions == ()
    assert deferred.unresolved == ("An open question",)
    assert [link.model_dump(mode="json") for link in links] == []


def test_multi_source_merge_uses_base_order_and_distinguishes_equal_question_ids() -> (
    None
):
    base = collection("a", "b", "c", unresolved=["Base concern"])
    other = collection("b", "d", unresolved=["Do not import"])
    result, links = transform_questions(
        [base, other],
        request(
            "merge",
            [selection("base", "b"), selection("other", "b")],
            [cq_question("joined", "Joint question?")],
        ),
    )
    assert [item.id for item in result.questions] == ["a", "joined", "c"]
    assert list(result.unresolved) == ["Base concern"]
    assert [link.model_dump(mode="json") for link in links] == [
        {
            "source_selection_index": 0,
            "source_question_id": "b",
            "result_question_id": "joined",
        },
        {
            "source_selection_index": 1,
            "source_question_id": "b",
            "result_question_id": "joined",
        },
    ]


@pytest.mark.parametrize("result_id", ["a", "b", "d"])
def test_merge_result_id_is_fresh_against_all_input_questions(result_id: str) -> None:
    with pytest.raises(InvalidRequest) as rejection:
        transform_questions(
            [collection("a", "b"), collection("c", "d")],
            request(
                "merge",
                [selection("base", "b"), selection("other", "c")],
                [cq_question(result_id, "Collision?")],
            ),
        )
    assert rejection.value.code == "cq.merge.id_not_fresh"


def test_transform_rejects_invalid_action_results_and_source_selection() -> None:
    source = collection("a", "b", "c")
    with pytest.raises(InvalidRequest) as rejection:
        transform_questions(
            [source],
            request(
                "keep",
                [selection("prior", "b")],
                [cq_question("b", "Changed?")],
            ),
        )
    assert rejection.value.code == "cq.keep.content_changed"
    with pytest.raises(InvalidRequest) as rejection:
        transform_questions(
            [source],
            request(
                "split",
                [selection("prior", "b")],
                [cq_question("part", "B1?"), cq_question("part", "B2?")],
            ),
        )
    assert rejection.value.code == "cq.result.ids_duplicate"
    with pytest.raises(InvalidRequest) as rejection:
        transform_questions(
            [source],
            request(
                "retire",
                [selection("prior", "missing")],
                [],
            ),
        )
    assert rejection.value.code == "cq.source.question_missing"


def test_author_requires_single_intent_with_no_selected_question() -> None:
    body = {
        "operation_id": "initial",
        "source_selections": [
            {
                "source": {"kind": "intent", "item_id": "initial"},
                "source_question_ids": [],
            },
        ],
        "action": "author",
        "results": [cq_question("first", "Who petitioned?")],
        "reason": "Record the research question.",
    }
    authored = CQDecisionRequest.model_validate(body)
    result, links = transform_questions([collection()], authored)
    assert [item.id for item in result.questions] == ["first"]
    assert [link.model_dump(mode="json") for link in links] == []
    with pytest.raises(ValidationError) as failure:
        CQDecisionRequest.model_validate(
            {
                **body,
                "source_selections": [
                    {
                        "source": {"kind": "intent", "item_id": "initial"},
                        "source_question_ids": ["existing"],
                    },
                ],
            }
        )
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [("value_error", ())]


def test_authoring_rejects_singular_source_contract() -> None:
    with pytest.raises(ValidationError) as failure:
        CQDecisionRequest.model_validate({
            "operation_id": "old",
            "source": {"kind": "decision", "item_id": "prior"},
            "source_question_ids": ["q1"],
            "action": "keep", "results": [cq_question("q1", "Original?")],
            "reason": "Keep it.",
        })
    assert {(error["loc"], error["type"]) for error in failure.value.errors()} == {
        (("source_selections",), "missing"),
        (("source",), "extra_forbidden"),
        (("source_question_ids",), "extra_forbidden"),
    }


def test_request_rejects_duplicate_sources_and_only_merge_can_combine() -> None:
    result = [cq_question("joined", "Joint?")]
    with pytest.raises(ValidationError) as failure:
        request("merge", [selection("same", "a"), selection("same", "b")], result)
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [("value_error", ())]
    with pytest.raises(ValidationError) as failure:
        request("defer", [selection("one", "a"), selection("two", "b")], [])
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [("value_error", ())]
    with pytest.raises(ValidationError) as failure:
        request("merge", [selection("one", "a"), selection("two")], result)
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [("value_error", ())]


def test_request_bounds_aggregate_selections_ids_and_results() -> None:
    with pytest.raises(ValidationError) as failure:
        request(
            "merge",
            [
                selection("one", *(f"a{i}" for i in range(60))),
                selection("two", *(f"b{i}" for i in range(41))),
            ],
            [cq_question("joined", "Joint?")],
        )
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [("value_error", ())]
    with pytest.raises(ValidationError):
        request(
            "merge",
            [selection(f"source{i}", "q") for i in range(101)],
            [cq_question("joined", "Joint?")],
        )
    with pytest.raises(ValidationError):
        request(
            "merge",
            [selection("one", "a", "b")],
            [cq_question(f"q{i}", "Question?") for i in range(101)],
        )


def test_saved_source_snapshots_accept_exactly_one_shape() -> None:
    old = {"source": {"collection": collection("a").model_dump(mode="json")}}
    new = {
        "sources": [{"collection": collection("a").model_dump(mode="json")}, {"collection": collection("b").model_dump(mode="json")}]
    }
    assert len(decision_sources(old)) == 1
    assert len(decision_sources(new)) == 2
    with pytest.raises(IntegrityViolation):
        decision_sources({**old, **new})
    with pytest.raises(IntegrityViolation):
        decision_sources({})
