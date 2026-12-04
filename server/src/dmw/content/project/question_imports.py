"""CQ Manager's frontend CSV download; parsing is complete before proposing edits."""

from __future__ import annotations

import csv
import io
from typing import TYPE_CHECKING, Final, NoReturn

from pydantic import ValidationError

from dmw.content.project.item_contents import CompetencyQuestionContent
from dmw.content.project.question_provenance import QuestionProvenance
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import date

MAXIMUM_EXPORT_CHARACTERS: Final = 5_000_000
MAXIMUM_QUESTIONS: Final = 1000
# Labels are emitted in the UI's current language, rather than stable field keys.
_GERMAN_LABELS: Final = {
    "Frage": "Question",
    "Schlagwörter": "Tags",
    "Beispielantwort": "Example answer",
}


def parse_question_export(content: str, export_date: date) -> tuple[CompetencyQuestionContent, ...]:
    """Require Question and ID selected in CQ Manager's English or German CSV export.

    Optional SPARQL is an explicit extension: the upstream UI omits that backend field.
    Other selected columns are retained as provenance, never made review decisions.
    """
    try:
        if len(content) > MAXIMUM_EXPORT_CHARACTERS:
            _invalid("The export is too large.")
        reader = csv.reader(io.StringIO(content.lstrip("\ufeff")), strict=True)
        headers = [_GERMAN_LABELS.get(label, label) for label in next(reader)]
        if len(set(headers)) != len(headers) or not {"Question", "ID"} <= set(headers):
            _invalid("Select Question and ID in the CQ Manager CSV export.")
        questions: list[CompetencyQuestionContent] = []
        seen: set[str] = set()
        for cells in reader:
            if len(cells) != len(headers) or len(questions) >= MAXIMUM_QUESTIONS:
                _invalid("Invalid CSV row width or too many questions.")
            row = dict(zip(headers, cells, strict=True))
            original_id = row["ID"].strip()
            if not original_id or original_id in seen:
                _invalid("Each question needs a unique original ID.")
            seen.add(original_id)
            questions.append(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question=row["Question"],
                    sparql=row.get("SPARQL", "").strip() or None,
                    example_answer=row.get("Example answer") or None,
                    expected_result=None,
                    tags=tuple(
                        tag.strip() for tag in row.get("Tags", "").split(",") if tag.strip()
                    ),
                    provenance=QuestionProvenance(
                        export_date=export_date,
                        original_id=original_id,
                        source_fields={
                            key: value
                            for key, value in row.items()
                            if key not in {"Question", "ID", "SPARQL", "Example answer", "Tags"}
                        },
                    ),
                )
            )
        if not questions:
            _invalid("The export contains no questions.")
    except (ValueError, StopIteration, csv.Error, ValidationError) as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE, "Malformed CQ Manager CSV export.", cause=error
        ) from error
    return tuple(questions)


def _invalid(message: str) -> NoReturn:
    raise ValueError(message)
