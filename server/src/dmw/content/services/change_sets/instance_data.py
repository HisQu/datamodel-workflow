"""Check the instance data an extraction step submits (knowledge-data.md K-9, workflows.md
W-6): an ABox written against the project's model at one content version.

Each statement is a Turtle fragment. The fragments are read with `entity:` bound to the
local individual namespace, and refused when they declare anything of the model: every
subject is an individual the extraction creates (no blank nodes), every predicate is a
property of the model (or `rdfs:label`, `rdfs:comment`), every `rdf:type` names a class of
the model. Then the shapes of the version run on the whole graph. Nothing is recorded
unless both pass, so the agent fixes a refusal in the same paid turn.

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
from dmw.content.services.change_sets.check_runs import library_checks
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import library_closure
from dmw.kernel.checks import CheckRequest, CheckStatus, FindingSeverity, RdfGraphSource
from dmw.kernel.errors import DmwError
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAME, LOCAL_ENTITY_NAMESPACE

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.checks import CheckReport
    from dmw.kernel.refs import CollectionVersionRef

ENTITY_PREFIX_DECLARATION: Final = f"@prefix entity: <{LOCAL_ENTITY_NAMESPACE}> .\n"
_ALLOWED_ANNOTATIONS: Final = frozenset({f"{RDFS_NAMESPACE}label", f"{RDFS_NAMESPACE}comment"})
_PROPERTY_KINDS: Final = frozenset(
    {
        OntologyTermKind.OBJECT_PROPERTY,
        OntologyTermKind.DATATYPE_PROPERTY,
        OntologyTermKind.ANNOTATION_PROPERTY,
    }
)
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
    report: CheckReport | None


@final
class InstanceDataService:
    __slots__ = ("_context", "_ontology")

    def __init__(self, context: ContentContext, ontology: OntologyService) -> None:
        self._context = context
        self._ontology = ontology

    async def check(
        self, content_version: CollectionVersionRef, *, prefixes: str, statements: Sequence[str]
    ) -> CheckedInstanceData:
        """The terms gate, then the version's shapes on the statements' triples."""
        checked = await self.check_terms(content_version, prefixes=prefixes, statements=statements)
        if checked.problems:
            return checked
        graph = "\n".join(line for statement in checked.statements for line in statement)
        report = await self._run_shapes(content_version, graph.encode())
        return CheckedInstanceData(checked.statements, _shape_problems(report), report)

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
        return CheckedInstanceData(lines, _distinct(problems), None)

    async def check_published(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        """The version's shapes and its consistency checks, in one run, on the model plus
        this instance data as it is published (N-Triples with stable IRIs): a release's
        members merged (D4). The report lists the consistency results, then the shapes ones."""
        return await self._run(content_version, graph, consistency=True)

    async def _run_shapes(self, content_version: CollectionVersionRef, graph: bytes) -> CheckReport:
        return await self._run(content_version, graph, consistency=False)

    async def _run(
        self, content_version: CollectionVersionRef, graph: bytes, *, consistency: bool
    ) -> CheckReport:
        """The version's model with `graph` as its only data: its shapes (and its
        libraries'), and with `consistency` the consistency checks too. Competency questions
        and test data are about the model, not the data."""
        context = self._context

        def build() -> tuple[CheckRequest, tuple[str, ...]]:
            store = context.open_store(content_version.collection_id)
            libraries = library_closure(context, content_version)
            request = check_request_for(
                store,
                content_version.commit,
                library_checks=library_checks(context, libraries, CheckedGraph.MODEL),
            )
            return (
                replace(
                    request,
                    data=(RdfGraphSource(name="instance data", turtle=graph),),
                    competency_question_checks=(),
                    test_data_checks=(),
                    run_consistency_checks=consistency,
                ),
                tuple(str(library.version) for library in libraries),
            )

        request, pins = await in_worker_thread(build)
        kind = "published-instance-data" if consistency else "instance-data"
        return await context.check_results.run(
            context.check_engine,
            request,
            scope=(str(content_version), kind, *pins),
        )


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
    if kinds.get(predicate.value) not in _PROPERTY_KINDS and predicate.value not in (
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


def _distinct(problems: Sequence[InstanceProblem]) -> tuple[InstanceProblem, ...]:
    return tuple(dict.fromkeys(problems))[:_MAXIMUM_PROBLEMS]


def _shape_problems(report: CheckReport) -> tuple[InstanceProblem, ...]:
    problems: list[InstanceProblem] = []
    for result in report.results:
        if result.status is CheckStatus.CANNOT_RUN:
            problems.append(InstanceProblem(None, f"The shapes could not run: {result.summary}"))
        for finding in result.findings:
            if finding.severity is FindingSeverity.VIOLATION:
                where = f" at {finding.focus}" if finding.focus else ""
                problems.append(
                    InstanceProblem(None, f"Shapes violation{where}: {finding.message}")
                )
    return _distinct(problems)
