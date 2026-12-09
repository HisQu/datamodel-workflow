"""The written parts of an ontology release: the competency questions with their results as
JSON and as a page, the gate's report, and the pull request's text (V14). Pure.

Each is made from the gate's own report at the release's model version, so what is published
is what the checks found, never a second run's words.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import (
    AtLeastOneSolution,
    BooleanAnswer,
    CheckKind,
    CompetencyQuestionCheck,
    ExactSolutions,
)
from dmw.kernel.json_forms import readable_json_bytes, readable_json_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.ontology_releases.release_files import ReleaseFile
    from dmw.content.ontology_releases.release_header import ReleaseHeader
    from dmw.kernel.checks import CheckReport, CheckResult, ExpectedAnswer, MaterialisedGraph

QUESTIONS_FORMAT: Final = "dmw-release-questions/1"

_SECTIONS: Final = (
    (CheckKind.CONSISTENCY, "Consistency"),
    (CheckKind.UNSATISFIABLE_CLASSES, "Unsatisfiable classes"),
    (CheckKind.SHAPES, "SHACL shapes"),
    (CheckKind.TEST_DATA, "Test data"),
    (CheckKind.COMPETENCY_QUESTION, "Competency questions"),
    (CheckKind.RUN, "The run"),
)


@dataclass(frozen=True, slots=True)
class ReleaseRecord:
    """Where the release was made: what a reader needs to find its run in DMW."""

    thread_id: str
    model_version: str
    """The project content version the run was bound to (`<collection>@<commit>`)."""


def questions_json(
    header: ReleaseHeader, questions: Sequence[CompetencyQuestionCheck], report: CheckReport
) -> bytes:
    """Each question's text, query, expected answer, inference mode and result."""
    results = {result.check_id: result for result in report.results}
    document = {
        "format": QUESTIONS_FORMAT,
        "ontology": header.ontology_iri,
        "version_iri": header.version_iri,
        "version": header.version,
        "engine": report.engine,
        "questions": [
            _question(question, results.get(question.check_id)) for question in questions
        ],
    }
    return readable_json_bytes(document)


def questions_page(
    header: ReleaseHeader, questions: Sequence[CompetencyQuestionCheck], report: CheckReport
) -> bytes:
    """The same as a page people read beside the documentation."""
    results = {result.check_id: result for result in report.results}
    sections = []
    for question in questions:
        result = results.get(question.check_id)
        status = result.status.value if result is not None else "not run"
        summary = f"<p>{escape(result.summary)}</p>" if result is not None else ""
        expected = readable_json_text(_expected(question.expected))
        sections.append(
            f'<section id="{escape(question.check_id)}">\n'
            f"<h2>{escape(question.title)}</h2>\n"
            f'<p class="status {escape(status)}">Result: {escape(status)} '
            f"(inference: {escape(question.inference.value)})</p>\n{summary}\n"
            f"<h3>Query</h3>\n<pre>{escape(question.query or '')}</pre>\n"
            f"<h3>Expected</h3>\n<pre>{escape(expected)}</pre>\n</section>"
        )
    title = f"{header.title} {header.version}: competency questions"
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{escape(title)}</title>\n</head>\n<body>\n<h1>{escape(title)}</h1>\n"
        f'<p>Release <a href="{escape(header.version_iri)}">{escape(header.version_iri)}</a>, '
        f"checked by {escape(report.engine)}.</p>\n" + "\n".join(sections) + "\n</body>\n</html>\n"
    ).encode("utf-8")


def release_report(
    header: ReleaseHeader, report: CheckReport, full: MaterialisedGraph, record: ReleaseRecord
) -> bytes:
    """The gate's report in Markdown: reasoning, then each kind of check with its results."""
    lines = [
        f"# {header.title} {header.version}: release report",
        "",
        f"- Version IRI: <{header.version_iri}>",
        f"- Result: **{report.status.value}**",
        f"- Checked by: {report.engine}",
        f"- Made in DMW: Thread `{record.thread_id}`, model version `{record.model_version}`",
        "",
        "## Reasoning",
        "",
        f"OWL 2 RL closure of the module by {full.engine}: {full.asserted_triple_count} asserted "
        f"triples, {full.inferred_triple_count} after closure. The full artefact holds them as "
        "ordinary triples, without the triples that hold for everything (`rdf:type owl:Thing`) "
        "and those about the W3C vocabularies' own terms. The main artefact is the module as "
        "authored; an ontology with modules is also published as its core and each module.",
    ]
    for kind, heading in _SECTIONS:
        results = [result for result in report.results if result.kind is kind]
        if not results:
            continue
        lines += [
            "",
            f"## {heading}",
            "",
            "| Check | Result | Findings | Summary |",
            "| --- | --- | --- | --- |",
        ]
        lines += [_row(result) for result in results]
    return ("\n".join(lines) + "\n").encode("utf-8")


def pull_request_text(
    header: ReleaseHeader,
    files: Sequence[ReleaseFile],
    report: CheckReport,
    record: ReleaseRecord,
) -> tuple[str, str]:
    """The pull request's title and description."""
    notes = [
        f"- {text}" + (f" ({language})" if language else "")
        for language, text in header.change_notes
    ]
    rows = [
        f"| `{file.path}` | {file.artefact.value} | {len(file.content)} | `{file.sha256[:16]}` |"
        for file in files
    ]
    body = "\n".join(
        [
            f"Release {header.version} of {header.title}, `{header.version_iri}`.",
            "",
            "## Changes",
            "",
            *notes,
            "",
            "## Gate",
            "",
            f"**{report.status.value}**: reasoning, consistency, SHACL shapes and competency "
            f"questions, by {report.engine}. The report is in the release's files.",
            "",
            "## Files",
            "",
            "| Path | Artefact | Bytes | SHA-256 |",
            "| --- | --- | --- | --- |",
            *rows,
            "",
            f"Made by DMW's release Workflow: Thread `{record.thread_id}`, model version "
            f"`{record.model_version}`. The files are generated; change the ontology in DMW and "
            "release again rather than editing them here.",
        ]
    )
    return f"Release {header.title} {header.version}", body + "\n"


def _question(question: CompetencyQuestionCheck, result: CheckResult | None) -> JsonValue:
    return {
        "id": question.check_id,
        "question": {"en": question.title},
        "sparql": question.query,
        "expected": _expected(question.expected),
        "inference": question.inference.value,
        "result": None
        if result is None
        else {
            "status": result.status.value,
            "summary": result.summary,
            "solution_count": result.solution_count,
        },
    }


def _expected(expected: ExpectedAnswer | None) -> JsonValue:
    if isinstance(expected, BooleanAnswer):
        return {"kind": "boolean", "value": expected.value}
    if isinstance(expected, AtLeastOneSolution):
        return {"kind": "at_least_one_solution"}
    if isinstance(expected, ExactSolutions):
        return {
            "kind": "solutions",
            "variables": list(expected.variables),
            "rows": [list(row) for row in expected.rows],
        }
    return None


def _row(result: CheckResult) -> str:
    title = (result.title or result.check_id).replace("|", "\\|")
    summary = result.summary.replace("|", "\\|").replace("\n", " ")
    return f"| {title} | {result.status.value} | {result.finding_count} | {summary} |"
