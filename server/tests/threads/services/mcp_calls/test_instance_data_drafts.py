"""Spec (threads.md T-3b): the draft file is read line by line. A statement line carries the
fields the submission takes; one line gives the shared prefixes; blank lines are skipped;
every line that is neither is a problem of its own, named by its line, and the other lines
are still read. A problem the submission's check finds on a statement is named by that
statement's line. The coverage counts what the checked triples say, with no project's
classes named in code. Pure; fictional text."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import ClaimKind
from dmw.threads import read_instance_data_draft
from dmw.threads.services.output_checks.instance_data_draft_checks import (
    MAXIMUM_LISTED_PROBLEMS,
    _listed,
)
from dmw.threads.services.output_checks.instance_data_drafts import coverage

if TYPE_CHECKING:
    from pydantic import JsonValue

PERSON: Final = "http://example.invalid/register#Person"
MENTION: Final = "http://example.invalid/register#Mention"
TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
NAME: Final = "<http://example.invalid/register#name>"

DRAFT: Final = "\n".join(
    (
        '{"prefixes": "@prefix ex: <http://example.invalid/register#> ."}',
        '{"turtle": "entity:ortwin a ex:Person .", '
        '"evidence": [{"segment_path": "head", "quote": "Ortwin Fabelmann"}]}',
        "",
        "{not one JSON object",
        '{"turtle": "entity:imma a ex:Person .", "evidence": []}',
        '{"turtle": "entity:imma a ex:Person .", "claim": "unresolved", '
        '"evidence": [{"segment_path": "1", "quote": "Imma", "occurrence": 2}]}',
        '{"turtle": "entity:x a ex:Person .", "evidence": [{"segment_path": "head", '
        '"quote": "x"}], "invented_field": 1}',
    )
)


def test_each_line_is_read_and_each_unreadable_line_is_named_by_its_number() -> None:
    draft = read_instance_data_draft(DRAFT, sha256="sha256:" + "0" * 64, size_bytes=len(DRAFT))

    assert draft.prefixes == "@prefix ex: <http://example.invalid/register#> ."
    assert [statement.turtle for statement in draft.statements] == [
        "entity:ortwin a ex:Person .",
        "entity:imma a ex:Person .",
    ]
    assert draft.lines == (2, 6), "each statement keeps its own line; the blank one is skipped"
    assert draft.statements[1].claim is ClaimKind.UNRESOLVED
    assert draft.statements[1].evidence[0].occurrence == 2
    assert [problem.get("line") for problem in draft.problems if isinstance(problem, dict)] == [
        4,
        5,
        7,
    ]


def test_a_second_prefixes_line_is_a_problem_of_that_line() -> None:
    text = '{"prefixes": "@prefix a: <urn:a#> ."}\n{"prefixes": "@prefix b: <urn:b#> ."}\n'
    draft = read_instance_data_draft(text, sha256="sha256:" + "0" * 64, size_bytes=len(text))

    assert draft.prefixes == "@prefix a: <urn:a#> ."
    assert [problem.get("line") for problem in draft.problems if isinstance(problem, dict)] == [2]


def test_a_check_problem_on_a_statement_is_named_by_that_statements_line() -> None:
    draft = read_instance_data_draft(DRAFT, sha256="sha256:" + "0" * 64, size_bytes=len(DRAFT))

    located = draft.located(
        [
            {"index": 1, "reason": "Evidence: the quote occurs nowhere"},
            {"index": None, "reason": "x"},
        ]
    )

    assert located == [
        {"line": 6, "reason": "Evidence: the quote occurs nowhere"},
        {"line": None, "reason": "x"},
    ]


def test_coverage_counts_statements_triples_individuals_and_individuals_per_class() -> None:
    ortwin, imma = "<urn:dmw:entity:ortwin>", "<urn:dmw:entity:imma>"
    checked = (
        (f"{ortwin} {TYPE} <{PERSON}> .", f'{ortwin} {NAME} "Ortwin Fabelmann" .'),
        (f"{imma} {TYPE} <{PERSON}> .", f"{imma} {TYPE} <{MENTION}> ."),
    )

    assert coverage(checked) == {
        "statements": 2,
        "triples": 4,
        "individuals": 2,
        "individuals_per_class": {MENTION: 1, PERSON: 2},
    }


def test_coverage_reads_a_literal_holding_spaces_and_dots_in_one_pass() -> None:
    literal = '"Ortwin .' + " " * 50_000 + '. Fabelmann"'
    named = f"<urn:dmw:entity:ortwin> {NAME} {literal} ."

    counted = coverage([[named, f"<urn:dmw:entity:ortwin> {TYPE} <{PERSON}> ."]])

    assert counted["triples"] == 2
    assert counted["individuals"] == 1
    assert counted["individuals_per_class"] == {PERSON: 1}


def test_a_check_lists_its_first_problems_and_counts_the_rest() -> None:
    problems: list[JsonValue] = [{"line": n, "reason": "Evidence: no quote"} for n in range(45)]

    listed = _listed(problems)

    assert listed[:MAXIMUM_LISTED_PROBLEMS] == problems[:MAXIMUM_LISTED_PROBLEMS]
    assert listed[MAXIMUM_LISTED_PROBLEMS:] == [
        {"line": None, "reason": "25 more problems are not listed: fix these, then check again."}
    ]
    assert _listed(problems[:3]) == problems[:3]
