"""Bounded, local SPARQL execution and exact reviewed-answer comparison."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal as TypingLiteral, cast

from pyparsing import ParseBaseException, ParseResults
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import RDF
from rdflib.paths import Path
from rdflib.plugins.sparql.algebra import translatePrologue, translateQuery
from rdflib.plugins.sparql.parser import parseQuery
from rdflib.plugins.sparql.parserutils import CompValue
from rdflib.query import ResultRow
from rdflib.term import Node


from datamodel_workflow.datamodel.validation.models import (
    CQResult,
    CompetencyQuestion,
    RdfTerm,
    SectionResult,
    ValidationPolicy,
    comparable_rdf_term,
)


def _walk(value: object) -> Iterable[CompValue]:
    if isinstance(value, CompValue):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, (list, tuple, ParseResults)):
        for child in value:
            yield from _walk(child)


def _term(value: Node) -> RdfTerm:
    if isinstance(value, URIRef):
        return RdfTerm("uri", str(value))
    if isinstance(value, BNode):
        return RdfTerm("bnode", str(value))
    if isinstance(value, Literal):
        return RdfTerm(
            "literal",
            str(value),
            str(value.datatype) if value.datatype else None,
            value.language,
        )
    raise TypeError(f"unsupported RDF term: {type(value).__name__}")


def _path_terms(value: object) -> set[str]:
    if isinstance(value, URIRef):
        return {str(value)}
    if isinstance(value, Path):
        children = getattr(value, "args", None)
        if children is None:
            children = (getattr(value, "arg", None),)
        return set().union(*(_path_terms(child) for child in children))
    return set()


def _readonly_query(query: str) -> tuple[str, CompValue]:
    """Parse the same bounded, network-free SPARQL subset for preview and check."""
    if len(query) > 50_000:
        raise ValueError("query exceeds the 50,000-character limit")
    try:
        parsed = parseQuery(query)
    except ParseBaseException as error:
        raise ValueError("invalid SPARQL query syntax") from error
    operation = parsed[1].name
    if operation not in {"AskQuery", "SelectQuery"}:
        raise ValueError("only read-only ASK and SELECT queries are allowed")
    forbidden = {"ServiceGraphPattern", "DatasetClause"}
    nodes = tuple(_walk(parsed))
    found = forbidden.intersection(node.name for node in nodes)
    if found:
        raise ValueError(f"forbidden query feature: {', '.join(sorted(found))}")
    prologue = translatePrologue(parsed[0], None)
    for node in nodes:
        if (
            node.name == "pname"
            and prologue.namespace_manager.store.namespace(node.prefix or "") is None
        ):
            raise ValueError(f"undeclared SPARQL prefix: {node.prefix or '<default>'}")
    return operation, translateQuery(parsed).algebra


def readonly_query_details(
    query: str,
) -> tuple[TypingLiteral["ASK", "SELECT"], tuple[str, ...]]:
    """Describe a CQ only when the checker will permit its query syntax."""
    inspected = inspected_query(query)
    return inspected.operation, inspected.variables


def _evaluate_query(
    nt_data: str,
    query: str,
    max_results: int,
) -> tuple[bool | None, list[dict[str, RdfTerm]] | None, list[str]]:
    inspected = inspected_query(query)
    graph = Graph().parse(data=nt_data, format="nt")
    result = graph.query(query)
    if inspected.operation == "ASK":
        return bool(result.askAnswer), None, list(inspected.references)
    rows: list[dict[str, RdfTerm]] = []
    for row in result:
        if len(rows) >= max_results:
            raise ValueError(f"SELECT result exceeds {max_results} rows")
        rows.append(
            {
                str(key): _term(term)
                for key, term in cast(ResultRow, row).asdict().items()
            }
        )
    return None, rows, list(inspected.references)


@dataclass(frozen=True)
class InspectedQuery:
    text: str
    operation: TypingLiteral["ASK", "SELECT"]
    references: tuple[str, ...]
    variables: tuple[str, ...]


def inspected_query(query: str) -> InspectedQuery:
    """Inspect the existing read-only grammar and its asserted schema references."""
    operation, algebra = _readonly_query(query)
    references: set[str] = set()
    for node in _walk(algebra):
        if node.name != "BGP":
            continue
        for _subject, predicate, obj in node.triples:
            if predicate != RDF.type:
                references.update(_path_terms(predicate))
            if predicate == RDF.type and isinstance(obj, URIRef):
                references.add(str(obj))

    return InspectedQuery(
        query,
        "ASK" if operation == "AskQuery" else "SELECT",
        tuple(sorted(references)),
        ()
        if operation == "AskQuery"
        else tuple(str(variable) for variable in algebra.PV),
    )


def execute_query(
    nt_data: str,
    query: str,
    policy: ValidationPolicy,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[bool | None, tuple[Mapping[str, RdfTerm], ...] | None, tuple[str, ...]]:
    """Run both parsing and evaluation in a killable, socket-disabled child."""
    ask, rows, references = bounded_executor(
        _evaluate_query,
        (nt_data, query, policy.max_results),
        seconds=policy.max_seconds,
        label="CQ",
    )
    return (
        ask,
        tuple(rows) if rows is not None else None,
        tuple(references),
    )


def _row_key(row: Mapping[str, RdfTerm]) -> tuple[tuple[str, RdfTerm], ...]:
    return tuple(sorted((key, comparable_rdf_term(term)) for key, term in row.items()))


def compare_answer(
    cq: CompetencyQuestion,
    ask: bool | None,
    rows: tuple[Mapping[str, RdfTerm], ...] | None,
) -> SectionResult:
    expected = cq.expected
    if expected is None:
        return SectionResult(
            "skipped",
            "unassessed: no reviewed expected answer",
        )
    if not expected.reviewed_revision.strip():
        return SectionResult("failed", "expected answer lacks review revision")
    if ask is not None:
        if expected.ask is None or expected.rows is not None:
            return SectionResult(
                "failed", "ASK expectation must contain an explicit boolean"
            )
        return SectionResult(
            "passed" if ask == expected.ask else "failed",
            "reviewed ASK answer matches"
            if ask == expected.ask
            else "reviewed ASK answer differs",
        )
    if expected.rows is None or expected.ask is not None or rows is None:
        return SectionResult("failed", "SELECT expectation must contain explicit rows")
    if any(
        term.kind == "bnode" for row in (*rows, *expected.rows) for term in row.values()
    ):
        return SectionResult(
            "failed", "blank-node comparison needs a reviewed matching policy"
        )
    matches = (
        tuple(_row_key(row) for row in rows)
        == tuple(_row_key(row) for row in expected.rows)
        if cq.ordered
        else Counter(_row_key(row) for row in rows)
        == Counter(_row_key(row) for row in expected.rows)
    )
    return SectionResult(
        "passed" if matches else "failed",
        "reviewed SELECT rows match" if matches else "reviewed SELECT rows differ",
    )


def evaluate_cq(
    cq: CompetencyQuestion,
    nt_data: str,
    policy: ValidationPolicy,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[CQResult, tuple[str, ...]]:
    if cq.scope != policy.scope:
        skipped = SectionResult(
            "skipped", f"{cq.scope} CQ outside {policy.scope} scope"
        )
        return CQResult(cq.cq_id, skipped, skipped), ()
    if cq.not_applicable_reason is not None:
        if not cq.not_applicable_reason.strip() or not cq.applicability_review_revision:
            failed = SectionResult(
                "failed", "not-applicable scope needs reason and review revision"
            )
            return CQResult(cq.cq_id, failed, failed), ()
        skipped = SectionResult(
            "skipped", "reviewed not-applicable scope: " + cq.not_applicable_reason
        )
        return CQResult(cq.cq_id, skipped, skipped), ()
    if not cq.query:
        skipped = SectionResult("skipped", "proposed CQ has no executable query")
        comparison = SectionResult(
            "failed" if policy.require_reviewed else "skipped",
            "unassessed: executable query unavailable",
        )
        return CQResult(cq.cq_id, skipped, comparison), ()
    try:
        ask, rows, references = execute_query(
            nt_data, cq.query, policy, bounded_executor=bounded_executor
        )
        comparison = compare_answer(cq, ask, rows)
        if cq.expected is None and policy.require_reviewed:
            comparison = SectionResult(
                "failed", "required CQ has no reviewed expectation"
            )
        return CQResult(
            cq.cq_id,
            SectionResult("passed", "read-only CQ executed"),
            comparison,
            ask,
            rows,
        ), references
    except (TimeoutError, ValueError, OSError) as exc:
        failed = SectionResult("failed", str(exc))
        return CQResult(
            cq.cq_id, failed, SectionResult("skipped", "CQ did not execute")
        ), ()
