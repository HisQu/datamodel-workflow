"""One check request for a whole model version (D-11, D-13). Synchronous.

Every ontology module is model; every few-shot example's output graph is data (reviews.md
R-6); every shapes graph is one shapes check; every competency question with a query is one
query check; the consistency checks always run. Check IDs are the items' `VersionRef`s, so
each result names exactly what it checked. Extracted data joins as data in M6.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files, required_blob
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.kernel.checks import (
    CheckRequest,
    CompetencyQuestionCheck,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import GitObjectId


def check_request_for(store: VersionStore, commit: GitObjectId) -> CheckRequest:
    model: list[RdfGraphSource] = []
    data: list[RdfGraphSource] = []
    shapes_checks: list[ShapesCheck] = []
    question_checks: list[CompetencyQuestionCheck] = []
    for item_file in list_item_files(store, commit):
        reference = str(VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob))
        content = required_blob(store, item_file.file.blob)
        match item_file.location.kind:
            case ProjectItemKind.ONTOLOGY_MODULE:
                model.append(RdfGraphSource(name=reference, turtle=content))
            case ProjectItemKind.SHAPES:
                inference = read_rdf_item_header(content).inference
                shapes_checks.append(
                    ShapesCheck(
                        check_id=reference,
                        shapes=RdfGraphSource(name=reference, turtle=content),
                        inference=inference if inference is not None else InferenceMode.NONE,
                    )
                )
            case ProjectItemKind.FEW_SHOT_EXAMPLE:
                example = parse_few_shot_example(content).content
                data.append(RdfGraphSource(name=reference, turtle=example.output_turtle.encode()))
            case ProjectItemKind.COMPETENCY_QUESTION:
                question = parse_competency_question(content).content
                if question.sparql is not None:
                    question_checks.append(
                        CompetencyQuestionCheck(
                            check_id=reference,
                            query=question.sparql,
                            expected=(
                                question.expected_result.to_expected_answer()
                                if question.expected_result is not None
                                else None
                            ),
                            inference=question.inference,
                        )
                    )
    return CheckRequest(
        model=tuple(model),
        data=tuple(data),
        shapes_checks=tuple(shapes_checks),
        competency_question_checks=tuple(question_checks),
        run_consistency_checks=True,
    )
