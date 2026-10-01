"""Pure CQ transformations over ordered, exact source collections."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from collections.abc import Sequence

from ...generation.stages.modelling import MAX_PROPOSED_QUESTIONS, ProposedQuestion
from ..context_models import CQDecisionLink, CQQuestionCollection
from .contracts import CQDecisionRequest


def _require_action_questions(
    questions: tuple[tuple[ProposedQuestion, ...], ...],
    selected: list[tuple[str, ...]],
    request: CQDecisionRequest,
) -> None:
    """Enforce the selected operation without changing question order or lineage."""
    results = request.results
    selected_count = sum(map(len, selected))
    action = request.action
    if action in {"keep", "reword"}:
        if selected_count != 1 or len(results) != 1 or results[0].id != selected[0][0]:
            raise InvalidRequest(
                "keep/reword requires one source and one result with the same ID",
                code="cq.edit.identity_mismatch",
            )
        original = next(
            question for question in questions[0] if question.id == selected[0][0]
        )
        if action == "keep" and results[0] != original:
            raise InvalidRequest(
                "keep must preserve the exact question", code="cq.keep.content_changed"
            )
        if action == "reword" and results[0] == original:
            raise InvalidRequest(
                "reword must change the question", code="cq.reword.content_unchanged"
            )
    elif action == "merge":
        if selected_count < 2 or len(results) != 1:
            raise InvalidRequest(
                "merge requires multiple selected questions and one result",
                code="cq.merge.cardinality",
            )
        if results[0].id in {
            question.id for source in questions for question in source
        }:
            raise InvalidRequest(
                "merged result needs a fresh distinct question ID",
                code="cq.merge.id_not_fresh",
            )
    elif action == "split":
        if selected_count != 1 or len(results) < 2:
            raise InvalidRequest(
                "split requires one source and multiple results",
                code="cq.split.cardinality",
            )
    elif results:
        raise InvalidRequest(
            "defer/retire cannot create result questions",
            code="cq.removal.results_forbidden",
        )


def transform_questions(
    collections: Sequence[CQQuestionCollection],
    request: CQDecisionRequest,
) -> tuple[CQQuestionCollection, tuple[CQDecisionLink, ...]]:
    """Retain unselected base questions; later sources contribute selected lineage."""
    if len(collections) != len(request.source_selections):
        raise IntegrityViolation(
            "CQ source collections differ from the ordered selections"
        )
    questions = tuple(collection.questions for collection in collections)
    selected: list[tuple[str, ...]] = []
    for source_questions, selection in zip(
        questions, request.source_selections, strict=True
    ):
        by_id = {question.id: question for question in source_questions}
        if len(by_id) != len(source_questions):
            raise IntegrityViolation(
                "saved CQ source has duplicate question identities"
            )
        if not set(selection.source_question_ids) <= by_id.keys():
            raise InvalidRequest(
                "selected question IDs must exist in the exact source",
                code="cq.source.question_missing",
            )
        selected.append(selection.source_question_ids)

    results = request.results
    result_ids = [question.id for question in results]
    if len(set(result_ids)) != len(result_ids):
        raise InvalidRequest(
            "result question IDs must be distinct", code="cq.result.ids_duplicate"
        )
    if request.action == "author":
        if questions[0]:
            raise InvalidRequest(
                "author requires an initial intent source",
                code="cq.author.intent_required",
            )
        return CQQuestionCollection(questions=results), ()

    _require_action_questions(questions, selected, request)

    base_selected = set(selected[0])
    retained = [
        question for question in questions[0] if question.id not in base_selected
    ]
    if set(result_ids) & {q.id for q in retained}:
        raise InvalidRequest(
            "result question IDs must be distinct from retained questions",
            code="cq.result.retained_id_collision",
        )
    if len(retained) + len(results) > MAX_PROPOSED_QUESTIONS:
        raise InvalidRequest("result has too many questions", code="cq.result.limit")
    first = next(
        index
        for index, question in enumerate(questions[0])
        if question.id in selected[0]
    )
    insertion = sum(
        question.id not in base_selected for question in questions[0][:first]
    )
    combined = retained[:insertion] + list(results) + retained[insertion:]
    collection = CQQuestionCollection(
        questions=tuple(combined),
        unresolved=collections[0].unresolved,
    )
    links = tuple(
        CQDecisionLink(
            source_selection_index=index,
            source_question_id=source_id,
            result_question_id=result.id,
        )
        for index, source_ids in enumerate(selected)
        for source_id in source_ids
        for result in results
    )
    return collection, links
