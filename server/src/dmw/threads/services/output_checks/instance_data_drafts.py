"""An agent step's instance data as a draft file (threads.md T-3b): one JSON object per line,
read into the statements the submission checks, each with its line number, so every problem
names the line the agent corrects. Its coverage counts what the checked triples say."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.threads.domain.instance_data_draft_lines import DraftPrefixesLine, DraftStatementLine
from dmw.threads.services.output_checks.instance_data_submission import (
    EvidenceDraft,
    StatementDraft,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

_RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"


@dataclass(frozen=True, slots=True)
class InstanceDataDraft:
    """The draft as read: its statements and the line each came from, the shared prefixes,
    the lines that are no statement, and the file's identity."""

    statements: tuple[StatementDraft, ...]
    lines: tuple[int, ...]
    """The line number of each statement, counting from 1."""
    prefixes: str
    problems: tuple[JsonValue, ...]
    """`{line, reason}` of each line that could not be read."""
    sha256: str
    size_bytes: int

    def located(self, problems: Sequence[JsonValue]) -> list[JsonValue]:
        """The submission's problems, each by its statement's line instead of its index;
        `line: null` for one about the whole draft."""
        located: list[JsonValue] = []
        for problem in problems:
            if not isinstance(problem, dict):
                continue
            index = problem.get("index")
            line = self.lines[index] if isinstance(index, int) and index < len(self.lines) else None
            located.append({"line": line, "reason": problem.get("reason")})
        return located


def read_instance_data_draft(text: str, *, sha256: str, size_bytes: int) -> InstanceDataDraft:
    """Each non-blank line is a statement or the one prefixes line; a line that is neither is
    a problem of its own, and the rest are still read."""
    statements: list[StatementDraft] = []
    lines: list[int] = []
    prefixes: list[str] = []
    problems: list[JsonValue] = []
    # Records end at a line feed alone: `splitlines` would also break inside a JSON string
    # at U+2028 or U+0085, which a quote may hold. A carriage return before it is JSON space.
    for number, raw in enumerate(text.split("\n"), start=1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as error:
            problems.append({"line": number, "reason": f"Not one JSON object: {error.msg}."})
            continue
        if isinstance(value, dict) and "prefixes" in value:
            try:
                prefixes.append(DraftPrefixesLine.model_validate(value).prefixes)
            except ValidationError as error:
                problems.append({"line": number, "reason": _first_error(error)})
            if len(prefixes) > 1:
                problems.append({"line": number, "reason": "Give the prefixes on one line only."})
            continue
        try:
            statement = DraftStatementLine.model_validate(value)
        except ValidationError as error:
            problems.append({"line": number, "reason": _first_error(error)})
            continue
        statements.append(
            StatementDraft(
                turtle=statement.turtle,
                evidence=tuple(
                    EvidenceDraft(
                        document=span.document,
                        segment_path=span.segment_path,
                        quote=span.quote,
                        occurrence=span.occurrence,
                    )
                    for span in statement.evidence
                ),
                note=statement.note,
                claim=statement.claim,
            )
        )
        lines.append(number)
    return InstanceDataDraft(
        statements=tuple(statements),
        lines=tuple(lines),
        prefixes=prefixes[0] if prefixes else "",
        problems=tuple(problems),
        sha256=sha256,
        size_bytes=size_bytes,
    )


def _first_error(error: ValidationError) -> str:
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"])
    return f"{where}: {first['msg']}." if where else f"{first['msg']}."


def coverage(statement_triples: Sequence[Sequence[str]]) -> dict[str, JsonValue]:
    """What the checked statements hold, for the agent to judge its own coverage: statements,
    triples, individuals (the distinct subjects) and individuals per class (`rdf:type`). No
    project's classes are named here; each project sees its own among the classes."""
    subjects: set[str] = set()
    typed: dict[str, set[str]] = {}
    triples = 0
    for statement in statement_triples:
        for line in statement:
            parts = _triple_parts(line)
            if parts is None:
                continue
            triples += 1
            subject, predicate, value = parts
            subjects.add(subject)
            if predicate == _RDF_TYPE:
                typed.setdefault(value.strip("<>"), set()).add(subject)
    return {
        "statements": len(statement_triples),
        "triples": triples,
        "individuals": len(subjects),
        "individuals_per_class": {name: len(typed[name]) for name in sorted(typed)},
    }


def _triple_parts(line: str) -> tuple[str, str, str] | None:
    """A canonical N-Triples line's subject, predicate and object, read in one linear pass: a
    backtracking pattern took quadratic time on a long literal with a run of spaces."""
    parts = line.split(None, 2)
    if len(parts) < 3:
        return None
    value = parts[2].rstrip()
    if not value.endswith("."):
        return None
    value = value[:-1].rstrip()
    return (parts[0], parts[1], value) if value else None
