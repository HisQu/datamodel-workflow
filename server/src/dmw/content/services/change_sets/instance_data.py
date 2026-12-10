"""Check the instance data an extraction step submits (knowledge-data.md K-9, workflows.md
W-6): an ABox written against the project's model at one content version.

Each statement is a Turtle fragment. The fragments are read with `entity:` bound to the
local individual namespace, and refused when they declare anything of the model: every
subject is an individual the extraction creates (no blank nodes), every predicate is a
property of the model (or `rdfs:label`, `rdfs:comment`), every `rdf:type` names a class of
the model. Then one run of the engine checks the whole graph in its order (E3; WI-8.2,
WI-8.3): the reasoning on the OWL 2 RL closure first, then the version's shapes. What the
shapes warn about on the data model alone is its own, not the data's (`brought_by_data`,
the review's rule, R-3): counted, not listed. Nothing is
recorded unless the run passes the acceptance gate (`acceptance_gate`): no contradiction, no
shapes violation, and nothing it waits on that could not run. A run without the reasoning
never passes. So the agent fixes a refusal in the same paid turn, and a person's edit and the
acceptance of a result (module D) pass this same check, which the result cache answers again.

A release (knowledge-data.md, D4) runs the terms gate again on each member, against one
model version (`check_terms`), then the shapes and the consistency checks once, on all
members merged as they are published, with their stable IRIs (`check_published`): a shape
that reads IRIs judges the frozen RDF, and a shape whose target's data comes from another
member sees it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.process.selectors import OntologyTermKind
from dmw.content.project.check_requests import check_request_for
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.rdf.terms import (
    RDF_TYPE,
    RDFS_NAMESPACE,
    BlankNode,
    Iri,
    RdfTriple,
    n_triples_line,
)
from dmw.content.reviews.shape_violations import brought_by_data, compares_with_base
from dmw.content.services.change_sets.check_runs import library_checks
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import library_closure
from dmw.content.services.project.term_alignments import model_context_graphs
from dmw.content.services.project.upstream_pins import pinned_repositories
from dmw.kernel.checks import (
    CheckKind,
    CheckRequest,
    CheckStatus,
    ClaimKind,
    DerivedGraph,
    FindingSeverity,
    InferenceMode,
    QuestionAnswer,
    RdfGraphSource,
    acceptance_gate,
    question_answer,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAME, LOCAL_ENTITY_NAMESPACE

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.checks import (
        CheckReport,
        CheckResult,
        CompetencyQuestionCheck,
        ReasoningProfile,
    )
    from dmw.kernel.refs import CollectionVersionRef

ENTITY_PREFIX_DECLARATION: Final = f"@prefix entity: <{LOCAL_ENTITY_NAMESPACE}> .\n"
_ALLOWED_ANNOTATIONS: Final = frozenset({f"{RDFS_NAMESPACE}label", f"{RDFS_NAMESPACE}comment"})
ADMITTED_PROPERTY_KINDS: Final = frozenset(
    {
        OntologyTermKind.OBJECT_PROPERTY,
        OntologyTermKind.DATATYPE_PROPERTY,
        OntologyTermKind.ANNOTATION_PROPERTY,
    }
)
"""The kinds of model term the terms gate admits as a predicate; shapes must name properties
of these kinds too (`shape_term_references.py`)."""
_MAXIMUM_PROBLEMS: Final = 50


@dataclass(frozen=True, slots=True)
class InstanceProblem:
    """What is wrong with statement `index` (counting from 0), or with the whole submission."""

    index: int | None
    reason: str


@dataclass(frozen=True, slots=True)
class CheckedInstanceData:
    """The triples of every statement, as canonical N-Triples lines in the statement's
    order, or the problems that stop the submission."""

    statements: tuple[tuple[str, ...], ...]
    problems: tuple[InstanceProblem, ...]
    """Each once, the first `_MAXIMUM_PROBLEMS` of them."""
    report: CheckReport | None
    problem_count: int | None = None
    """Every problem found: the gate's violations as the engine counts them, each occurrence
    listed or not, and every other problem once; `None`: as many as `problems` holds."""

    @property
    def problems_found(self) -> int:
        return len(self.problems) if self.problem_count is None else self.problem_count

    @property
    def status(self) -> CheckStatus:
        """Whether the data may be accepted (E3): `FAILED` for statements the terms gate
        refused before the engine ran, else the acceptance gate's verdict on the report, so
        no report and a report without the reasoning are both `CANNOT_RUN`."""
        if self.report is None:
            return CheckStatus.FAILED if self.problems else CheckStatus.CANNOT_RUN
        status = acceptance_gate(self.report).status
        if status is CheckStatus.PASSED and self.problems:
            return CheckStatus.FAILED  # an interpretive claim, which no engine check sees
        return status


@final
class InstanceDataService:
    __slots__ = ("_context", "_ontology")

    def __init__(self, context: ContentContext, ontology: OntologyService) -> None:
        self._context = context
        self._ontology = ontology

    async def check(  # noqa: PLR0913 - the statements and what they are checked with
        self,
        content_version: CollectionVersionRef,
        *,
        prefixes: str,
        statements: Sequence[str],
        claims: Sequence[ClaimKind] = (),
        reasoning_profile: ReasoningProfile | None = None,
        questions: Sequence[CompetencyQuestionCheck] = (),
        version_questions: bool = False,
    ) -> CheckedInstanceData:
        """The terms gate, then the reasoning in `reasoning_profile` (the engine's own when
        `None`) and the version's shapes, in the engine's order, on the statements' triples
        together. With each statement's claim (R6), an interpretive one is a problem; a
        submission records it as it is, and its acceptance passes them. `questions` are
        asked over the admitted triples in the same run, their results in the report beside
        the gate's, which never reads them: an example's own questions (ADR-0045 D3). With
        `version_questions`, the version's own and its libraries' questions are asked too, in
        a run of their own, without their expected answers: which of them this data answers
        (`question_answer`), a check step's information on a Run's result (K-9)."""
        if claims and len(claims) != len(statements):
            message = "claims, when given, name one kind per statement"
            raise ValueError(message)
        checked = await self.check_terms(content_version, prefixes=prefixes, statements=statements)
        if checked.problems:
            return checked
        graph = "\n".join(line for statement in checked.statements for line in statement)
        data = graph.encode()
        report = await self._run(
            content_version,
            data,
            kind="instance-data",
            reasoning_profile=reasoning_profile,
            shapes_on_closure=True,
            questions=questions,
        )
        if compares_with_base(report.results):
            # The same request on the data model alone, its context graphs included, once per
            # version (the cache answers after): its warnings are the data model's own.
            model = await self._run(
                content_version,
                b"",
                kind="model-alone-shapes",
                reasoning_profile=reasoning_profile,
                shapes_on_closure=True,
                questions=questions,
            )
            report = replace(report, results=brought_by_data(report.results, model.results))
        problems = (*_claim_problems(claims), *_gate_problems(report))
        if version_questions:
            asked = await self._run(
                content_version,
                data,
                kind="instance-data-questions",
                reasoning_profile=reasoning_profile,
                version_questions=True,
            )
            report = replace(report, results=(*report.results, *asked.results))
        return _checked(checked.statements, problems, report)

    async def check_terms(
        self, content_version: CollectionVersionRef, *, prefixes: str, statements: Sequence[str]
    ) -> CheckedInstanceData:
        """The terms gate alone: every statement parses and uses only the model's terms for
        individuals named `entity:<local>`. No shapes run, so `report` is `None`."""
        model = await self._ontology.model_graph(content_version)
        kinds = {iri: term.kind for iri, term in model.terms.items()}
        syntax = self._context.item_files.rdf.syntax
        limit = self._context.item_files.rdf.limits.maximum_item_triples

        def parse() -> tuple[list[list[RdfTriple]], list[InstanceProblem]]:
            parsed: list[list[RdfTriple]] = []
            problems: list[InstanceProblem] = []
            for index, statement in enumerate(statements):
                text = f"{ENTITY_PREFIX_DECLARATION}{prefixes}\n{statement}".encode()
                try:
                    triples = list(syntax.parse_turtle(text, maximum_triples=limit).triples)
                except DmwError as error:
                    triples = []
                    problems.append(
                        InstanceProblem(index, f"The Turtle is invalid: {error.message}")
                    )
                else:
                    problems.extend(
                        InstanceProblem(index, reason)
                        for triple in triples
                        if (reason := _refusal(triple, kinds)) is not None
                    )
                    if not triples:
                        problems.append(InstanceProblem(index, "The statement holds no triple."))
                parsed.append(triples)
            return parsed, problems

        parsed, problems = await in_worker_thread(parse)
        lines = tuple(
            tuple(sorted({n_triples_line(triple) for triple in triples})) for triples in parsed
        )
        return _checked(lines, problems, None)

    async def check_published(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        """The version's shapes and its consistency checks, in one run, on the model plus
        this instance data as it is published (N-Triples with stable IRIs): a release's
        members merged (D4). The report lists the consistency results, then the shapes ones."""
        return await self._run(content_version, graph, kind="published-instance-data")

    async def answers_without_data(
        self, content_version: CollectionVersionRef, questions: Sequence[CompetencyQuestionCheck]
    ) -> CheckReport:
        """`questions` over the version's model with no instance data: which answers the data
        model gives alone, a readiness rehearsal's control (ADR-0045 D3)."""
        return await self._run(content_version, b"", kind="model-alone", questions=questions)

    async def derived(
        self, content_version: CollectionVersionRef, graphs: Sequence[bytes]
    ) -> tuple[DerivedGraph, ...]:
        """What follows from each of `graphs` alone under the version's model and derivation
        rules, its libraries' included (checks.md DR-2): rebuilt on every call, never stored.
        The version is read once for all of them. A run that cannot build one says why in its
        `problem`. A version without rules reasons for nothing a reader is shown, so it skips
        the engine and derives nothing."""
        request, _ = await in_worker_thread(
            lambda: self._version_request(content_version, context_graphs=False)
        )
        if not request.derivation_rules:
            return tuple(DerivedGraph(n_triples=b"") for _ in graphs)
        return tuple(
            [
                await self._context.check_engine.derive(
                    (*request.model, *request.held),
                    (RdfGraphSource(name="instance data", turtle=graph),),
                    request.derivation_rules,
                )
                for graph in graphs
            ]
        )

    def _version_request(
        self, content_version: CollectionVersionRef, *, context_graphs: bool
    ) -> tuple[CheckRequest, tuple[str, ...]]:
        """The version's model request with its libraries' checks, and the libraries' pins."""
        context = self._context
        libraries = library_closure(context, content_version)
        request = check_request_for(
            context.open_store(content_version.collection_id),
            content_version.commit,
            library_checks=library_checks(context, libraries, CheckedGraph.MODEL),
            context_graphs=(
                model_context_graphs(context, content_version, None) if context_graphs else ()
            ),
            repositories=pinned_repositories(context, content_version),
        )
        return request, tuple(str(library.version) for library in libraries)

    async def _run(  # noqa: PLR0913 - the graph and how the run checks it
        self,
        content_version: CollectionVersionRef,
        graph: bytes,
        *,
        kind: str,
        reasoning_profile: ReasoningProfile | None = None,
        shapes_on_closure: bool = False,
        questions: Sequence[CompetencyQuestionCheck] = (),
        version_questions: bool = False,
    ) -> CheckReport:
        """The version's model with `graph` as its only data: the consistency checks, then
        its shapes (and its libraries'), in the engine's order. With `shapes_on_closure`,
        every shape validates the closure the reasoning built, whatever its item says, so
        data typed only by inference is checked too (WI-8.2, R8); the stored shapes stay as
        they are. `questions` are asked with the version's context graphs, as its own
        questions are: a readiness check's example questions over that example's admitted
        output. With `version_questions`, only the version's model questions are asked over
        `graph`, in a run of their own, so they never change what the gate's run admits or
        reports: each without its expected answer and its test data, which are fixed for the
        version's own examples and no extraction's data must give (proposal section 9). A
        run refused as a whole reads as each question not runnable."""
        context = self._context
        asks = bool(questions) or version_questions

        def build() -> tuple[CheckRequest, tuple[str, ...]]:
            request, pins = self._version_request(content_version, context_graphs=asks)
            shapes = () if version_questions else request.shapes_checks
            if shapes_on_closure:
                shapes = tuple(replace(check, inference=InferenceMode.OWL_2_RL) for check in shapes)
            unanswered = (
                tuple(
                    replace(question, expected=None, test_data=None)
                    for question in request.competency_question_checks
                )
                if version_questions
                else ()
            )
            return (
                replace(
                    request,
                    data=(RdfGraphSource(name="instance data", turtle=graph),),
                    shapes_checks=shapes,
                    competency_question_checks=unanswered
                    if version_questions
                    else tuple(questions),
                    test_data_checks=(),
                    run_consistency_checks=not version_questions,
                    reasoning_profile=reasoning_profile,
                ),
                pins,
            )

        request, pins = await in_worker_thread(build)
        report = await context.check_results.run(
            context.check_engine,
            request,
            scope=(str(content_version), kind, *pins),
        )
        if not version_questions:
            return report
        refused = next((r for r in report.results if r.kind is CheckKind.RUN), None)
        return replace(
            report,
            results=tuple(_found_in_data(result) for result in report.results)
            if refused is None
            else tuple(
                replace(
                    refused,
                    check_id=question.check_id,
                    kind=CheckKind.COMPETENCY_QUESTION,
                    title=question.title,
                )
                for question in request.competency_question_checks
            ),
        )


def _found_in_data(result: CheckResult) -> CheckResult:
    """A version question asked without its expected answer: its summary says what the data
    gives, not that the question has no answer to compare."""
    if question_answer(result) is QuestionAnswer.NOT_RUNNABLE:
        return result
    count = result.solution_count or 0
    summary = (
        f"This data gives {count} answer{'' if count == 1 else 's'}."
        if count
        else "This data gives no answer."
    )
    return replace(result, summary=summary)


def _refusal(triple: RdfTriple, kinds: dict[str, OntologyTermKind]) -> str | None:  # noqa: PLR0911
    subject, predicate, value = triple.subject, triple.predicate, triple.object
    if isinstance(subject, BlankNode) or isinstance(value, BlankNode):
        return "Blank nodes are not allowed: name the individual `entity:<local name>`."
    if not _is_entity(subject):
        return (
            f"The subject <{subject.value}> is not an individual of this extraction: "
            "extraction creates individuals only (`entity:<local name>`), never data model terms."
        )
    name = subject.value.removeprefix(LOCAL_ENTITY_NAMESPACE)
    if not LOCAL_ENTITY_NAME.match(name):
        return f"'{name}' is no valid local name."
    if predicate == RDF_TYPE:
        if not isinstance(value, Iri) or kinds.get(value.value) is not OntologyTermKind.CLASS:
            return (
                f"{_shown(value)} is no class of the bound data model, "
                "so nothing can have this type."
            )
        return None
    if kinds.get(predicate.value) not in ADMITTED_PROPERTY_KINDS and predicate.value not in (
        _ALLOWED_ANNOTATIONS
    ):
        return f"<{predicate.value}> is no property of the bound data model."
    if isinstance(value, Iri) and _is_entity(value):
        name = value.value.removeprefix(LOCAL_ENTITY_NAMESPACE)
        if not LOCAL_ENTITY_NAME.match(name):
            return f"'{name}' is no valid local name."
    elif isinstance(value, Iri) and value.is_w3c_vocabulary_term():
        return f"<{value.value}> is a term of a W3C vocabulary, not an individual or a value."
    return None


def _is_entity(term: object) -> bool:
    return isinstance(term, Iri) and term.value.startswith(LOCAL_ENTITY_NAMESPACE)


def _shown(term: object) -> str:
    return f"<{term.value}>" if isinstance(term, Iri) else "This value"


def _checked(
    statements: tuple[tuple[str, ...], ...],
    problems: Sequence[InstanceProblem],
    report: CheckReport | None,
) -> CheckedInstanceData:
    """Each problem once, the first `_MAXIMUM_PROBLEMS` listed. The count takes the gate's
    violations as the engine counts them, every occurrence, listed or not, and every other
    problem once, so it never depends on where a listing stops."""
    distinct = tuple(dict.fromkeys(problems))
    count = len(distinct)
    if report is not None:
        blocking = acceptance_gate(report).blocking
        listed = {problem for result in blocking for problem in _violation_problems(result)}
        count = sum(problem not in listed for problem in distinct) + sum(
            len(_violation_problems(result))
            if result.violation_count is None
            else result.violation_count
            for result in blocking
        )
    return CheckedInstanceData(statements, distinct[:_MAXIMUM_PROBLEMS], report, count)


def _claim_problems(claims: Sequence[ClaimKind]) -> tuple[InstanceProblem, ...]:
    """Each interpretive statement (R6): extraction asserts only what its passage states."""
    return tuple(
        InstanceProblem(
            index,
            "The statement is interpretive: extraction asserts only what the passage states. "
            "Remove it, or mark it unresolved.",
        )
        for index, claim in enumerate(claims)
        if claim is ClaimKind.INTERPRETIVE
    )


def _gate_problems(report: CheckReport) -> tuple[InstanceProblem, ...]:
    """What keeps the report from passing the acceptance gate, in the report's order."""
    gate = acceptance_gate(report)
    problems: list[InstanceProblem] = []
    if gate.reasoning_missing:
        problems.append(
            InstanceProblem(
                None, "The reasoning did not run, so nothing showed the data consistent."
            )
        )
    for result in gate.blocking:
        what = _BLOCKING_NAMES[result.kind]
        if result.status is CheckStatus.CANNOT_RUN:
            problems.append(InstanceProblem(None, f"The {what} could not run: {result.summary}"))
        problems.extend(_violation_problems(result))
    return tuple(problems)


def _violation_problems(result: CheckResult) -> list[InstanceProblem]:
    """The violations a blocking result lists, as problems."""
    problems: list[InstanceProblem] = []
    for finding in result.findings:
        if finding.severity is FindingSeverity.VIOLATION:
            where = f" at {finding.focus}" if finding.focus else ""
            message = f"{_FINDING_NAMES[result.kind]}{where}: {finding.message}"
            problems.append(InstanceProblem(None, message))
    return problems


_BLOCKING_NAMES: Final = {
    CheckKind.CONSISTENCY: "reasoning",
    CheckKind.SHAPES: "shapes",
    CheckKind.RUN: "checks",
}
_FINDING_NAMES: Final = {
    CheckKind.CONSISTENCY: "Contradiction",
    CheckKind.SHAPES: "Shapes violation",
    CheckKind.RUN: "Check run",
}
