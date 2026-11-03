"""The question coverage record (workflow-design-proposal.md 0.4, Modelling step 8; §0, the
"Coverage artifact"; D4): propose adds it to its change set as an artifact of schema
`dmw-question-coverage/1`, and DMW checks its content when the artifact is committed or read.
For each reviewed question: what answers it and why, or why not, with its evidence. A question
the agent finds missing is a row without an item, suggested by the agent. A row claims no check
result: the check step after the coverage step gives that ("an argument is not an executed
check", §0). Pure; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent

if TYPE_CHECKING:
    from pydantic import JsonValue

SCHEMA: Final = "dmw-question-coverage/1"
QUESTION: Final = "0192f0e2-0000-7000-8000-000000000043"
ENTRY: Final = f"0192f0e2-0000-7000-8000-000000000030@{'1' * 40}"


def _row(**changes: JsonValue) -> dict[str, JsonValue]:
    """A reviewed question the change set answers, with one passage as its evidence."""
    row: dict[str, JsonValue] = {
        "question": QUESTION,
        "text": "Which benefice did a cleric ask for?",
        "origin": "reviewed",
        "answer": "answers",
        "by": ["ex:Benefice"],
        "argument": "The change adds benefices and who asked for them.",
        "evidence": [{"segment": f"{ENTRY}#head", "quote": "par. eccl."}],
    }
    return {**row, **changes}


def _artifact(content: JsonValue) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Question coverage",
            "media_type": "application/json",
            "schema": SCHEMA,
            "derived_from": [],
            "content": content,
        }
    )


def test_a_coverage_record_names_its_entries_and_a_row_for_each_question() -> None:
    suggested = _row(question=None, origin="suggested_by_agent", answer="open", by=[])

    artifact = _artifact({"entries": [ENTRY], "questions": [_row(), suggested]})

    assert artifact.schema_name == SCHEMA


@pytest.mark.parametrize(
    "content",
    [
        {"entries": [ENTRY], "questions": [_row(check="pass")]},
        {"entries": [ENTRY], "questions": [_row(question=None)]},
        {"entries": [ENTRY], "questions": [_row(origin="suggested_by_agent")]},
        {"entries": [ENTRY], "questions": [_row(answer="maybe")]},
        {"entries": [ENTRY]},
        "Added a benefice class.",
    ],
    ids=[
        "claims a check result",
        "reviewed without its question",
        "suggested with a question",
        "an unknown answer",
        "no rows",
        "text",
    ],
)
def test_a_coverage_record_that_does_not_fit_its_schema_is_refused(content: JsonValue) -> None:
    with pytest.raises(ValidationError):
        _artifact(content)
