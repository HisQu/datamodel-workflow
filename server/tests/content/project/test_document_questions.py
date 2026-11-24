"""Spec: the competency questions connected to a document (document-view.md §1, "Connected
data"). A question counts where its `test_data` example's source is a version or a segment of
the document, any version of it; a question without test data, or whose example comes from
another document or from no document, does not. Fictional content only."""

from __future__ import annotations

from typing import Final

from dmw.content.domain.project_items import CompetencyQuestionVersion
from dmw.content.project.item_contents import CompetencyQuestionContent
from dmw.content.services.project.document_questions import connected_questions
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

DOCUMENT: Final = ItemId.generate()
OTHER_DOCUMENT: Final = ItemId.generate()


def _question(words: str, test_data: ItemId | None) -> CompetencyQuestionVersion:
    content = CompetencyQuestionContent.model_validate(
        {
            "kind": "competency_question",
            "question": words,
            "sparql": None,
            "example_answer": None,
            "expected_result": None,
            "test_data": None if test_data is None else str(test_data),
            "tags": [],
        }
    )
    return CompetencyQuestionVersion(VersionRef.parse(f"{ItemId.generate()}@{'a' * 40}"), content)


def test_a_question_is_connected_only_through_its_examples_source_in_the_document() -> None:
    on_segment, on_version, elsewhere, sourceless = (ItemId.generate() for _ in range(4))
    questions = [
        _question("Which provisions does the entry record?", on_segment),
        _question("Who petitions?", on_version),
        _question("Which places are named?", elsewhere),
        _question("Which dates are given?", sourceless),
        _question("How many entries name a benefice?", None),
    ]
    sources = {
        str(on_segment): f"{DOCUMENT}@{'1' * 40}#subentry.1",
        str(on_version): f"{DOCUMENT}@{'2' * 40}",
        str(elsewhere): f"{OTHER_DOCUMENT}@{'1' * 40}",
        str(sourceless): None,
    }

    found = connected_questions(questions, sources, DOCUMENT)

    assert [(question.question, question.source) for question in found] == [
        ("Which provisions does the entry record?", f"{DOCUMENT}@{'1' * 40}#subentry.1"),
        ("Who petitions?", f"{DOCUMENT}@{'2' * 40}"),
    ]
