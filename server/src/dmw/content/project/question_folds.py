"""Folding competency questions into one (D6 fold; Johannes, 2026-11-03: "Consolidate in
DMWs review for now, we can still attach the CQ manager later with daniels help").

A curator names one question to keep and others that ask the same. The kept question may
take new words, and records each folded one with its import provenance; the folded ones
are removed. Folded questions are remembered on the question kept, so a CQ Manager
re-import doesn't bring them back (built provisionally, awaiting acceptance).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.edit_operations import RemoveItem, ReplaceItem
from dmw.content.project.item_contents import (
    MAXIMUM_FOLDED_QUESTIONS,
    CompetencyQuestionContent,
    FoldedQuestion,
    QuestionText,
)
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.project.competency_question_files import StoredCompetencyQuestion
    from dmw.content.project.edit_operations import ProjectEdit
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId

_QUESTION_TEXT: Final[TypeAdapter[str]] = TypeAdapter(QuestionText)


@dataclass(frozen=True, slots=True)
class QuestionFold:
    """Keep `keep`, fold every question in `fold` into it; `question`: its new words, if
    any. Refused as `INVALID_VALUE` on `fold` unless it names at least one question besides
    `keep`, each once, and on `question` if the new words are blank or too long."""

    keep: ItemId
    fold: tuple[ItemId, ...]
    question: str | None = None

    def __post_init__(self) -> None:
        if not self.fold:
            raise _invalid(field="fold", message="Name at least one question to fold.")
        if self.keep in self.fold or len(set(self.fold)) != len(self.fold):
            raise _invalid(
                field="fold", message="Name each question once, and the kept one only as kept."
            )
        if self.question is not None:
            try:
                words = _QUESTION_TEXT.validate_python(self.question)
            except ValidationError as error:
                raise _invalid(
                    field="question", message="The kept question needs 1 to 2000 characters."
                ) from error
            object.__setattr__(self, "question", words)


def folded_questions_at(
    store: VersionStore, commit: GitObjectId, fold: QuestionFold
) -> tuple[StoredCompetencyQuestion, tuple[StoredCompetencyQuestion, ...]]:
    """The kept question and the folded ones at `commit`. `INVALID_VALUE` on the field
    naming an item the commit doesn't hold, or one that is no competency question."""
    return _question_at(store, commit, fold.keep, "keep"), tuple(
        _question_at(store, commit, item_id, "fold") for item_id in fold.fold
    )


def _question_at(
    store: VersionStore, commit: GitObjectId, item_id: ItemId, field: str
) -> StoredCompetencyQuestion:
    for kind in ProjectItemKind:
        for path in item_paths(kind, item_id):
            stored = store.read_file(commit, path)
            if stored is None:
                continue
            if kind is not ProjectItemKind.COMPETENCY_QUESTION:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "Only competency questions can be folded.",
                    details={"field": field, "item_id": str(item_id), "kind": kind.value},
                )
            return parse_competency_question(required_blob(store, stored.blob))
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        "The change set's head holds no item with this ID.",
        details={"field": field, "item_id": str(item_id)},
    )


def fold_edits(
    fold: QuestionFold,
    kept: StoredCompetencyQuestion,
    folded: Sequence[StoredCompetencyQuestion],
) -> tuple[ProjectEdit, ...]:
    """The edits of the fold: the kept question with its new words and the folded ones
    recorded, then each folded question removed. A folded question's own record moves
    along, so a question folded twice still names all it holds."""
    recorded = list(kept.content.folded)
    for question in folded:
        recorded.append(
            FoldedQuestion(
                item_id=str(question.item_id),
                question=question.content.question,
                provenance=question.content.provenance,
            )
        )
        recorded.extend(question.content.folded)
    words = kept.content.question if fold.question is None else fold.question
    content = _recording(kept.content, tuple(recorded), field="fold", question=words)
    return (
        ReplaceItem(item_id=kept.item_id, content=content),
        *(
            RemoveItem(kind=ProjectItemKind.COMPETENCY_QUESTION, item_id=question.item_id)
            for question in folded
        ),
    )


def with_kept_history(
    replacement: CompetencyQuestionContent, stored: CompetencyQuestionContent
) -> CompetencyQuestionContent:
    """`replacement` with the history `stored` records: its import provenance, unless the
    replacement names one, and every fold. It is history, so an edit that never read it,
    such as one from the MCP question card, doesn't drop it."""
    if replacement.provenance is None and stored.provenance is not None:
        replacement = replacement.model_copy(update={"provenance": stored.provenance})
    named = {entry.item_id for entry in replacement.folded}
    missing = tuple(entry for entry in stored.folded if entry.item_id not in named)
    if not missing:
        return replacement
    return _recording(
        replacement,
        (*missing, *replacement.folded),
        field="folded",
        question=replacement.question,
    )


def _recording(
    content: CompetencyQuestionContent,
    folded: tuple[FoldedQuestion, ...],
    *,
    field: str,
    question: str,
) -> CompetencyQuestionContent:
    """`content` with `question` and recording `folded`, validated as its file will be read:
    refused on `field` past the limit."""
    try:
        return CompetencyQuestionContent.model_validate(
            {**dict(content), "question": question, "folded": folded}
        )
    except ValidationError as error:
        raise _invalid(
            field=field,
            message=f"A question records at most {MAXIMUM_FOLDED_QUESTIONS} folded ones.",
        ) from error


def fold_message(fold: QuestionFold, comment: str | None) -> str:
    """The commit message: which questions were folded into which, and the curator's
    comment."""
    folded = ", ".join(str(item_id) for item_id in fold.fold)
    message = f"Fold competency questions {folded} into {fold.keep}"
    return f"{message}\n\n{comment}" if comment else message


def _invalid(*, field: str, message: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, message, details={"field": field})
