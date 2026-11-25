"""The competency questions connected to a document, for its page (document-view.md §1,
"Connected data"): a question merged on `main` whose `test_data` names a few-shot example whose
`source` is a version or a segment of the document. Only that recorded link counts; nothing is
inferred, and a question asked of the whole corpus stays in the Data model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.domain.project_items import CompetencyQuestionVersion, FewShotExampleVersion
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId, ProjectId


@dataclass(frozen=True, slots=True)
class DocumentQuestion:
    reference: VersionRef
    """The question's version on `main`."""
    question: str
    source: str
    """Where its example comes from: a version or a segment of the document."""


def connected_questions(
    questions: Iterable[CompetencyQuestionVersion],
    example_sources: Mapping[str, str | None],
    document_id: ItemId,
) -> list[DocumentQuestion]:
    """The questions whose `test_data` example, by item ID in `example_sources`, comes from the
    document, in the order given."""
    found: list[DocumentQuestion] = []
    for question in questions:
        test_data = question.content.test_data
        source = None if test_data is None else example_sources.get(str(test_data))
        if source is not None and _document_of(source) == document_id:
            found.append(DocumentQuestion(question.reference, question.content.question, source))
    return found


def _document_of(source: str) -> ItemId:
    """The document a validated example source names (`FewShotExampleContent.source`)."""
    if SEGMENT_SEPARATOR in source:
        return SegmentRef.parse(source).document.item_id
    return VersionRef.parse(source).item_id


@final
class DocumentQuestions:
    __slots__ = ("_project_content",)

    def __init__(self, project_content: ProjectContentService) -> None:
        self._project_content = project_content

    async def of_document(
        self, project_id: ProjectId, document_id: ItemId
    ) -> list[DocumentQuestion]:
        """The connected questions at the head of `main`; a project without content has none.
        Only the examples a question names are opened."""
        content = self._project_content
        if await content.find_project_content(project_id) is None:
            return []
        version = await content.latest_version(project_id)
        questions: list[CompetencyQuestionVersion] = []
        async for reference in content.iter_item_references(
            version, ProjectItemKind.COMPETENCY_QUESTION
        ):
            opened = await content.open_item(reference)
            if isinstance(opened, CompetencyQuestionVersion) and opened.content.test_data:
                questions.append(opened)
        named = {str(question.content.test_data) for question in questions}
        sources: dict[str, str | None] = {}
        async for reference in content.iter_item_references(
            version, ProjectItemKind.FEW_SHOT_EXAMPLE
        ):
            if str(reference.item_id) in named:
                example = await content.open_item(reference)
                if isinstance(example, FewShotExampleVersion):
                    sources[str(reference.item_id)] = example.content.source
        return connected_questions(questions, sources, document_id)
