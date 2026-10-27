"""Spec: threads.md, As built: fork continuation and reruns, review branches (Sol review,
design limit 2; built provisionally, awaiting acceptance). The reviews of an annotation
result proposed to project content form one chain, each reviewing the one before; two
reviews of the same result are refused, because no rule says which branch proposes.
Results that go to knowledge data are not proposed this way. Pure; fictional items."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import WorkflowInputDeclaration
from dmw.content.process.value_kinds import ValueKind
from tests.content.process.test_process_item_checks import (
    LABEL_LIST,
    _agent_step,
    _paths,
    _reference,
    _Repository,
    _step,
    _workflow,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

ANNOTATE: Final = _reference(60)
REVIEW: Final = _reference(61)


def _repository(destination: str) -> _Repository:
    repository = _Repository()
    repository.add(
        ANNOTATE,
        _step(
            _agent_step(
                placeholders={
                    "labels": {
                        "source": "selector",
                        "selector": {
                            "kind": "label_list",
                            "version": 1,
                            "label_list": {"version": str(LABEL_LIST)},
                            "include_examples": "none",
                            "include_guidelines": False,
                        },
                    }
                },
                tools={
                    "dmw": ["read_skill", "submit_annotations"],
                    "item_tools": [],
                    "skill_servers": [],
                },
                output={
                    "kind": "annotations",
                    "label_list_placeholder": "labels",
                    "required": True,
                    "destination": destination,
                },
            )
        ),
    )
    repository.add(
        REVIEW,
        _step(
            {
                "kind": "human",
                "name": "Review the annotations",
                "description": "",
                "instructions": "Check the fictional annotations.",
                "inputs": {"annotations": {"accepts": ["annotations"], "required": True}},
                "response": {
                    "kind": "review_output",
                    "input": "annotations",
                    "comment": "optional",
                },
            }
        ),
    )
    return repository


def _use(key: str, step: object, reviews: str | None = None) -> JsonValue:
    return {
        "key": key,
        "step": str(step),
        "role": "main",
        "start": "automatic",
        "input_bindings": (
            {"annotations": {"from_step": reviews, "part": "result"}} if reviews is not None else {}
        ),
    }


def _problems(steps: list[JsonValue], destination: str = "content_change_set") -> set[str]:
    return _paths(_workflow(steps), _repository(destination))


def test_one_chain_of_reviews_is_valid() -> None:
    assert (
        _problems(
            [
                _use("annotate", ANNOTATE),
                _use("review", REVIEW, reviews="annotate"),
                _use("second_review", REVIEW, reviews="review"),
            ]
        )
        == set()
    )


@pytest.mark.parametrize(
    ("steps", "path"),
    [
        (
            [
                _use("annotate", ANNOTATE),
                _use("review", REVIEW, reviews="annotate"),
                _use("other_review", REVIEW, reviews="annotate"),
            ],
            "content.steps.2.input_bindings.annotations",
        ),
        (
            [
                _use("annotate", ANNOTATE),
                _use("review", REVIEW, reviews="annotate"),
                _use("tail_one", REVIEW, reviews="review"),
                _use("tail_two", REVIEW, reviews="review"),
            ],
            "content.steps.3.input_bindings.annotations",
        ),
    ],
    ids=["two reviews of the agent", "two reviews of a review"],
)
def test_branching_reviews_of_a_proposed_result_are_refused(
    steps: list[JsonValue], path: str
) -> None:
    assert path in _problems(steps)


def test_results_for_knowledge_data_may_be_reviewed_twice() -> None:
    steps = [
        _use("annotate", ANNOTATE),
        _use("review", REVIEW, reviews="annotate"),
        _use("other_review", REVIEW, reviews="annotate"),
    ]
    assert _problems(steps, destination="knowledge_data") == set()


def test_a_required_slot_nothing_binds_is_valid_only_when_a_person_is_asked_for_it() -> None:
    """W-7 invariant 4 as amended (Johannes, 27 Oct, point 8; built provisionally with
    ADR-0032, awaiting acceptance): the Workflow declares the input, so its step asks."""
    unbound = _workflow([_use("review", REVIEW)])
    assert _paths(unbound, _repository("content_change_set")) == {"content.steps.0.input_bindings"}

    asked = unbound.model_copy(
        update={
            "declared_inputs": (
                WorkflowInputDeclaration(
                    name="annotations",
                    accepts=(TypeRef.of_stored(ValueKind.ANNOTATIONS),),
                    required=True,
                    label="Annotations",
                    description="The fictional annotations a person brings.",
                    destination="review.annotations",
                ),
            )
        }
    )
    assert _paths(asked, _repository("content_change_set")) == set()
