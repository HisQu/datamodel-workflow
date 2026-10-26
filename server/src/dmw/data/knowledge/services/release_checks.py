"""Check a release as a whole before it is frozen (D4, accepted by Johannes 2026-10-26):
"SHACL and RDF rules are the semantic layer … They are the main gate".

1. **One model version.** Every member is checked against the project's newest merged model
   version when the checks start. A member made against an older one is checked again,
   never upgraded silently: if it fails, the report says which member, against which
   version, and why.
2. **Each member's terms** pass module B's gate for submitted instance data (K-9): its
   statements use only the model's terms for its own individuals. An annotation result
   states nothing of the model, so there is nothing to check (`no_instance_data`).
3. **The whole.** The version's shapes (and its pinned libraries') and the consistency
   checks run once, on the model plus every member's instance data merged as it is
   published, with the members' stable IRIs. So a shape that reads IRIs judges the frozen
   RDF, and a shape whose target's data comes from another member sees that data. Each
   listed shapes violation is mapped back to the members its triples involve. The engine
   lists a bounded number of findings per check: when a failed check lists fewer than it
   found, a member no listed violation involves is `not_determined`, never a pass, and
   never assumed to fail.

The report is bounded (`release_report_budget`): if the member entries and the most
checks one run may hold cannot fit its stored size, the release is refused before any check
runs; a run asking for more checks than allowed runs none (`too_many_checks`). Either way the
report says so in one `cannot_run` result, never a pass.

The checkers are module B's (`ReleaseSources`); the engine is module D's (checks.md).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.release_checks import (
    MemberCheck,
    MemberCheckStatus,
    MemberProblem,
    ReleaseChecks,
    ShapesOutcome,
    TermsOutcome,
    attribution_complete,
)
from dmw.data.knowledge.graphs.instance_assertions import named_triples
from dmw.data.knowledge.services.release_sources import written_against
from dmw.kernel.checks import CheckKind, CheckStatus, FindingSeverity
from dmw.kernel.rdf import Quad, canonical_n_triples, term_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.domain.release_report_budget import ReportLimits
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.services.release_sources import ReleaseSources
    from dmw.kernel.checks import CheckFinding, CheckReport
    from dmw.kernel.refs import CollectionVersionRef


@dataclass(frozen=True, slots=True)
class _Published:
    """One member with instance data as the release publishes it, and what its terms gate
    found."""

    quads: tuple[Quad, ...]
    statement_of_line: dict[str, int]
    """Each published triple, as an N-Triples line, and the statement that says it."""
    terms: frozenset[str]
    """Every subject and object it names, in N-Triples syntax."""
    term_problems: tuple[MemberProblem, ...]


async def check_release(
    sources: ReleaseSources,
    content_version: CollectionVersionRef,
    records: Sequence[ExtractionRecord],
    iris: KnowledgeIris,
    limits: ReportLimits,
) -> ReleaseChecks:
    """The release's check report. Every check runs, so a refusal names every member a
    listed problem involves."""
    largest = tuple(_largest_entry(record.facts) for record in records)
    refused = ReleaseChecks.before_run(str(content_version), largest, limits)
    if refused is not None:
        return refused
    published: dict[str, _Published] = {}
    for record in records:
        facts = record.facts
        if facts.instance_data is not None:
            problems = await sources.check_terms(
                content_version,
                ["\n".join(statement.triples) for statement in facts.instance_data.statements],
            )
            published[str(facts.key)] = _published(facts, iris, problems)
    graph = canonical_n_triples(quad for member in published.values() for quad in member.quads)
    report = await sources.check_published(content_version, graph)
    shapes = _of_kinds(report, {CheckKind.SHAPES, CheckKind.RUN})
    consistency = _of_kinds(report, {CheckKind.CONSISTENCY, CheckKind.UNSATISFIABLE_CLASSES})
    members = tuple(_member(record.facts, published, shapes) for record in records)
    return ReleaseChecks.of(str(content_version), members, shapes, consistency, limits)


def _largest_entry(facts: ExtractionFacts) -> MemberCheck:
    """The member's entry at its largest, for the size check before the run."""
    return MemberCheck(
        extraction=str(facts.key),
        written_against=written_against(facts),
        status=MemberCheckStatus.NO_INSTANCE_DATA,
        terms=TermsOutcome.FAILED,
        shapes=ShapesOutcome.NOT_DETERMINED,
        problems=(),
    )


def _published(
    facts: ExtractionFacts, iris: KnowledgeIris, term_problems: tuple[MemberProblem, ...]
) -> _Published:
    graph = iris.extraction(facts.key)
    quads: list[Quad] = []
    statement_of_line: dict[str, int] = {}
    terms: set[str] = set()
    for index, statement in enumerate(named_triples(facts, iris)):
        for subject, predicate, value in statement:
            quad = Quad(subject, predicate, value, graph)
            quads.append(quad)
            line = canonical_n_triples((quad,)).decode().rstrip("\n")
            statement_of_line.setdefault(line, index)
            terms.update((term_text(subject), term_text(value)))
    return _Published(tuple(quads), statement_of_line, frozenset(terms), term_problems)


def _of_kinds(report: CheckReport, kinds: set[CheckKind]) -> CheckReport:
    return replace(report, results=tuple(r for r in report.results if r.kind in kinds))


def _member(
    facts: ExtractionFacts, published: dict[str, _Published], shapes: CheckReport
) -> MemberCheck:
    member = published.get(str(facts.key))
    if member is None:
        return MemberCheck(
            extraction=str(facts.key),
            written_against=written_against(facts),
            status=MemberCheckStatus.NO_INSTANCE_DATA,
            terms=None,
            shapes=None,
            problems=(),
        )
    violations = tuple(
        problem
        for result in shapes.results
        for finding in result.findings
        if finding.severity is FindingSeverity.VIOLATION
        and (problem := _involving(finding, member)) is not None
    )
    terms = TermsOutcome.FAILED if member.term_problems else TermsOutcome.PASSED
    if violations:
        outcome = ShapesOutcome.FAILED
    elif any(result.status is CheckStatus.CANNOT_RUN for result in shapes.results):
        outcome = ShapesOutcome.CANNOT_RUN
    elif not attribution_complete(shapes):
        outcome = ShapesOutcome.NOT_DETERMINED
    else:
        outcome = ShapesOutcome.PASSED
    return MemberCheck(
        extraction=str(facts.key),
        written_against=written_against(facts),
        status=_overall(terms, outcome),
        terms=terms,
        shapes=outcome,
        problems=(*member.term_problems, *violations),
    )


def _overall(terms: TermsOutcome, shapes: ShapesOutcome) -> MemberCheckStatus:
    if terms is TermsOutcome.FAILED or shapes is ShapesOutcome.FAILED:
        return MemberCheckStatus.FAILED
    match shapes:
        case ShapesOutcome.CANNOT_RUN:
            return MemberCheckStatus.CANNOT_RUN
        case ShapesOutcome.NOT_DETERMINED:
            return MemberCheckStatus.NOT_DETERMINED
        case _:
            return MemberCheckStatus.PASSED


def _involving(finding: CheckFinding, member: _Published) -> MemberProblem | None:
    """The violation as this member's problem, if one of its published triples is involved
    or it names the focus node: at the statement that says the triple, if one does."""
    statements = [
        member.statement_of_line[triple.n_triples]
        for triple in finding.involved_triples
        if triple.n_triples in member.statement_of_line
    ]
    if not statements and finding.focus not in member.terms:
        return None
    where = f" at {finding.focus}" if finding.focus else ""
    return MemberProblem(
        statement=min(statements) if statements else None,
        reason=f"Shapes violation{where}: {finding.message}",
    )
