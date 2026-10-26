"""Consistency and unsatisfiable classes, as far as OWL 2 RL shows them (FR-MODEL-5).

OWL 2 RL detects inconsistency only through its rules whose head is *false*. `reasonable`
materialises the closure but never reports them, so each rule runs here as a SPARQL query
over the closure. Every solution is one finding that lists the triples involved: for a
disjointness violation, the disjointness axiom and both type assertions, each marked
asserted or inferred. Full DL reasoning is out of RL's reach; NRESE fills it behind the
same contract (Q-4).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.data.checks.outcomes import CheckCannotRun, finished_result, plural
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckFinding,
    CheckKind,
    FindingSeverity,
    InferenceMode,
    InvolvedTriple,
    RuleSet,
)

if TYPE_CHECKING:
    from dmw.data.checks.check_graphs import CheckGraphs
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult

_RDF: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
_RDFS: Final = "http://www.w3.org/2000/01/rdf-schema#"
_OWL: Final = "http://www.w3.org/2002/07/owl#"
_PREFIXES: Final = f"PREFIX rdf: <{_RDF}> PREFIX rdfs: <{_RDFS}> PREFIX owl: <{_OWL}> "

type _Pattern = tuple[str, str, str]
"""An involved triple: each part a variable (`?x`) or a full IRI."""


@dataclass(frozen=True, slots=True)
class _FalseRule:
    name: str
    where: str
    focus: str
    message: str
    """With `{variable}` placeholders, filled with the solution's terms."""
    involved: tuple[_Pattern, ...]


_TYPE: Final = f"{_RDF}type"
_SUBCLASS: Final = f"{_RDFS}subClassOf"
_DISJOINT: Final = f"{_OWL}disjointWith"

CONSISTENCY_RULES: Final = (
    _FalseRule(
        name="cax-dw",
        where="?c1 owl:disjointWith ?c2 . ?x a ?c1 , ?c2 .",
        focus="x",
        message="{x} is an instance of {c1} and {c2}, which are disjoint.",
        involved=(("?c1", _DISJOINT, "?c2"), ("?x", _TYPE, "?c1"), ("?x", _TYPE, "?c2")),
    ),
    _FalseRule(
        name="cax-adc",
        where="?d a owl:AllDisjointClasses ; owl:members ?list . "
        "?list rdf:rest*/rdf:first ?c1 . ?list rdf:rest*/rdf:first ?c2 . "
        "FILTER(?c1 != ?c2 && STR(?c1) < STR(?c2)) ?x a ?c1 , ?c2 .",
        focus="x",
        message="{x} is an instance of {c1} and {c2}, which are pairwise disjoint.",
        involved=(("?x", _TYPE, "?c1"), ("?x", _TYPE, "?c2")),
    ),
    _FalseRule(
        name="cls-nothing2",
        where="?x a owl:Nothing .",
        focus="x",
        message="{x} is an instance of owl:Nothing.",
        involved=(("?x", _TYPE, f"{_OWL}Nothing"),),
    ),
    _FalseRule(
        name="cls-com",
        where="?c1 owl:complementOf ?c2 . ?x a ?c1 , ?c2 .",
        focus="x",
        message="{x} is an instance of {c1} and of its complement {c2}.",
        involved=(
            ("?c1", f"{_OWL}complementOf", "?c2"),
            ("?x", _TYPE, "?c1"),
            ("?x", _TYPE, "?c2"),
        ),
    ),
    _FalseRule(
        name="prp-irp",
        where="?p a owl:IrreflexiveProperty . ?x ?p ?x .",
        focus="x",
        message="{x} is related to itself by the irreflexive property {p}.",
        involved=(("?p", _TYPE, f"{_OWL}IrreflexiveProperty"), ("?x", "?p", "?x")),
    ),
    _FalseRule(
        name="prp-asyp",
        where="?p a owl:AsymmetricProperty . ?x ?p ?y . ?y ?p ?x .",
        focus="x",
        message="{x} and {y} are related both ways by the asymmetric property {p}.",
        involved=(
            ("?p", _TYPE, f"{_OWL}AsymmetricProperty"),
            ("?x", "?p", "?y"),
            ("?y", "?p", "?x"),
        ),
    ),
    _FalseRule(
        name="prp-pdw",
        where="?p1 owl:propertyDisjointWith ?p2 . ?x ?p1 ?y . ?x ?p2 ?y .",
        focus="x",
        message="{x} is related to {y} by {p1} and {p2}, which are disjoint properties.",
        involved=(
            ("?p1", f"{_OWL}propertyDisjointWith", "?p2"),
            ("?x", "?p1", "?y"),
            ("?x", "?p2", "?y"),
        ),
    ),
    _FalseRule(
        name="eq-diff1",
        where="?x owl:sameAs ?y . ?x owl:differentFrom ?y .",
        focus="x",
        message="{x} and {y} are stated to be the same and different.",
        involved=(("?x", f"{_OWL}sameAs", "?y"), ("?x", f"{_OWL}differentFrom", "?y")),
    ),
)

UNSATISFIABLE_CLASS_RULES: Final = (
    _FalseRule(
        name="subclass-of-nothing",
        where="?c rdfs:subClassOf owl:Nothing . FILTER(isIRI(?c) && ?c != owl:Nothing)",
        focus="c",
        message="{c} can have no instances: it is a subclass of owl:Nothing.",
        involved=(("?c", _SUBCLASS, f"{_OWL}Nothing"),),
    ),
    _FalseRule(
        name="subclass-of-disjoint-classes",
        where="?c rdfs:subClassOf ?c1 , ?c2 . ?c1 owl:disjointWith ?c2 . FILTER(isIRI(?c))",
        focus="c",
        message="{c} can have no instances: it is a subclass of {c1} and {c2}, which are disjoint.",
        involved=(("?c", _SUBCLASS, "?c1"), ("?c", _SUBCLASS, "?c2"), ("?c1", _DISJOINT, "?c2")),
    ),
    _FalseRule(
        name="disjoint-with-superclass",
        where="?c owl:disjointWith ?c2 ; rdfs:subClassOf ?c2 . FILTER(isIRI(?c))",
        focus="c",
        message="{c} can have no instances: it is disjoint with its own superclass {c2}.",
        involved=(("?c", _DISJOINT, "?c2"), ("?c", _SUBCLASS, "?c2")),
    ),
    _FalseRule(
        # OWL 2 RL's scm-int: a class below an intersection is below each of its parts.
        # `reasonable` 0.4.4 derives `C ⊑ D` from `C ≡ D` but never `D ⊑ A`, `D ⊑ B` for
        # `D = A ⊓ B`, so the rule follows the intersection's list itself.
        name="subclass-of-disjoint-intersection",
        where="?c rdfs:subClassOf ?d . ?d owl:intersectionOf ?list . "
        "?list rdf:rest*/rdf:first ?c1 . ?list rdf:rest*/rdf:first ?c2 . "
        "?c1 owl:disjointWith ?c2 . FILTER(isIRI(?c))",
        focus="c",
        message="{c} can have no instances: it lies within the intersection of {c1} and {c2}, "
        "which are disjoint.",
        involved=(
            ("?c", _SUBCLASS, "?d"),
            ("?d", f"{_OWL}intersectionOf", "?list"),
            ("?c1", _DISJOINT, "?c2"),
        ),
    ),
)


CONSISTENCY_RULE_SET: Final = RuleSet(
    name="OWL 2 RL subset", rules=tuple(rule.name for rule in CONSISTENCY_RULES)
)
"""OWL 2 RL has more rules with a false head (`prp-npa1`, `cls-maxc1` and others); these
are the ones DMW runs, so a pass is no proof of consistency (AUD-12)."""
UNSATISFIABLE_CLASS_RULE_SET: Final = RuleSet(
    name="OWL 2 RL closure patterns",
    rules=tuple(rule.name for rule in UNSATISFIABLE_CLASS_RULES),
)


def run_consistency_check(graphs: CheckGraphs, limits: CheckLimits) -> CheckResult:
    findings = _findings_of(CONSISTENCY_RULES, graphs)
    ran = _ran(CONSISTENCY_RULE_SET)
    summary = (
        f"{plural(len(findings), 'contradiction')} found by {ran}."
        if findings
        else f"No contradiction found by {ran}."
    )
    result = finished_result(
        CONSISTENCY_CHECK_ID,
        CheckKind.CONSISTENCY,
        summary=summary,
        findings=findings,
        maximum_listed=limits.maximum_findings_per_check,
    )
    return replace(result, rule_set=CONSISTENCY_RULE_SET)


def run_unsatisfiable_classes_check(graphs: CheckGraphs, limits: CheckLimits) -> CheckResult:
    findings = _findings_of(UNSATISFIABLE_CLASS_RULES, graphs)
    classes = {finding.focus for finding in findings}
    ran = _ran(UNSATISFIABLE_CLASS_RULE_SET)
    summary = (
        f"{plural(len(classes), 'unsatisfiable class', 'unsatisfiable classes')} found by {ran}."
        if findings
        else f"No unsatisfiable class found by {ran}."
    )
    result = finished_result(
        UNSATISFIABLE_CLASSES_CHECK_ID,
        CheckKind.UNSATISFIABLE_CLASSES,
        summary=summary,
        findings=findings,
        maximum_listed=limits.maximum_findings_per_check,
    )
    return replace(result, rule_set=UNSATISFIABLE_CLASS_RULE_SET)


def _ran(rule_set: RuleSet) -> str:
    """`the OWL 2 RL subset (8 rules)`: what a summary says ran."""
    return f"the {rule_set.name} ({plural(len(rule_set.rules), 'rule')})"


def _findings_of(rules: tuple[_FalseRule, ...], graphs: CheckGraphs) -> list[CheckFinding]:
    default_graph = graphs.sparql_graphs(InferenceMode.OWL_2_RL)
    store = graphs.sparql_store()
    findings: list[CheckFinding] = []
    for rule in rules:
        solutions = store.query(
            f"{_PREFIXES}SELECT DISTINCT * WHERE {{ {rule.where} }}", default_graph=default_graph
        )
        if not isinstance(solutions, pyoxigraph.QuerySolutions):
            raise CheckCannotRun(
                CannotRunReason.ENGINE_FAILED, f"Rule {rule.name} gave no solutions."
            )
        findings.extend(_finding(rule, solution, graphs) for solution in solutions)
    return sorted(
        findings, key=lambda finding: (finding.rule or "", finding.focus or "", finding.message)
    )


def _finding(
    rule: _FalseRule, solution: pyoxigraph.QuerySolution, graphs: CheckGraphs
) -> CheckFinding:
    def bound(part: str) -> pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.Literal:
        if not part.startswith("?"):
            return pyoxigraph.NamedNode(part)
        term = solution[part[1:]]
        if not isinstance(term, pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.Literal):
            raise CheckCannotRun(
                CannotRunReason.ENGINE_FAILED, f"Rule {rule.name} left {part} unbound."
            )
        return term

    involved: list[InvolvedTriple] = []
    for subject_part, predicate_part, object_part in rule.involved:
        subject, predicate, object_ = bound(subject_part), bound(predicate_part), bound(object_part)
        if isinstance(subject, pyoxigraph.Literal) or not isinstance(
            predicate, pyoxigraph.NamedNode
        ):
            continue
        triple = pyoxigraph.Triple(subject, predicate, object_)
        involved.append(
            InvolvedTriple(n_triples=f"{triple} .", asserted=graphs.is_asserted(triple))
        )
    return CheckFinding(
        message=rule.message.format_map(_SolutionTerms(solution)),
        severity=FindingSeverity.VIOLATION,
        focus=str(bound(f"?{rule.focus}")),
        rule=rule.name,
        involved_triples=tuple(involved),
    )


class _SolutionTerms(dict[str, str]):
    """`str.format_map` source: a placeholder reads the solution's term in N-Triples form."""

    def __init__(self, solution: pyoxigraph.QuerySolution) -> None:
        super().__init__()
        self._solution = solution

    def __missing__(self, variable: str) -> str:
        term = self._solution[variable]
        return "unbound" if term is None else str(term)
