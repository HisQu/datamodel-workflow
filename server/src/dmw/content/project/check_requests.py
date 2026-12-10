"""The check requests of a whole model version (D-11, D-13, process-governance.md PG-3).
Synchronous.

**Model.** Every ontology module of the domain model (`graph: model`) is model; DMW's
shipped terms vocabulary is held beside it (reasoned on, never checked), unless the version
develops its own (the caller says so, from its closure, J-15 a); every few-shot example's
output graph is data
(reviews.md R-6), except an example with expected violations, which is test data checked alone
(X-05); every shapes graph of the model is one shapes check, the project's and its pinned
libraries' (checks.md TA-2); every competency question of the model is one check, which
without a query or an expected answer is not checked (H-01); the consistency checks always
run. A pinned library's question carries the test data it is asked over, so it runs in every
project that pins the library. The model's derivation rules run in the order of their names,
the project's before its libraries' (checks.md DR-1). The context graphs (the bound reference
vocabularies, the change context) come from the caller. A module of the DMW process ontology
(`graph: process`) is the process checks' model, never the domain model's. A module the
model holds because another of its modules imports it from another repository
(`held_modules`, by the version's pins) is held: reasoned on, never checked (package
held-imports, built provisionally, awaiting acceptance).

**Process.** The second request of a change set that touches process items: the process
graph and the change context are data, the DMW process ontology is model, every shapes
item and question with `graph: process` is a check, and the consistency checks run first on
the closure (F72). So ontology checks never see process triples, and process checks never
see model triples.

Check IDs are the items' `VersionRef`s, so each result names exactly what it checked.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import held_modules
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.derivation_rule_files import parse_derivation_rule
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CheckReport,
    CheckRequest,
    CompetencyQuestionCheck,
    ContextGraph,
    DerivationRule,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
    ShapeViolation,
    TestDataCheck,
)
from dmw.kernel.dmw_terms import DMW_TERMS_TURTLE, DMW_TERMS_VOCABULARY_NAME
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.project.item_contents import CompetencyQuestionContent
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId

PROCESS_GRAPH_SOURCE: Final = "process graph"
CHANGE_CONTEXT_SOURCE: Final = "change context"
_PROCESS_REASONING_CHECK_IDS: Final = {
    check_id: f"process:{check_id}"
    for check_id in (CONSISTENCY_CHECK_ID, UNSATISFIABLE_CLASSES_CHECK_ID)
}
"""The process report's consistency results, named apart from the model's: a check run
holds both reports, and reviews key results by ID."""
_MAXIMUM_MODULE_TRIPLES: Final = 1_000_000
"""A stored module passed the item limits when it was stored; this only bounds a read."""


@dataclass(frozen=True, slots=True)
class CheckedItemFile:
    """One item file of a version that its checks read: its kind, ID, `VersionRef` text and
    stored bytes."""

    kind: ProjectItemKind
    item_id: ItemId
    reference: str
    content: bytes


CHECKED_ITEM_KINDS: Final = frozenset(
    {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.COMPETENCY_QUESTION,
        ProjectItemKind.DERIVATION_RULE,
    }
)


@dataclass(frozen=True, slots=True)
class VersionChecks:
    """What a version's checks read and ask, from its item files (`version_checks`)."""

    model: tuple[RdfGraphSource, ...]
    data: tuple[RdfGraphSource, ...]
    test_data: tuple[TestDataCheck, ...]
    shapes_checks: dict[CheckedGraph, list[ShapesCheck]]
    question_checks: dict[CheckedGraph, list[CompetencyQuestionCheck]]
    derivation_rules: tuple[DerivationRule, ...] = ()
    """The model's rules, by name (checks.md DR-1)."""
    held: tuple[RdfGraphSource, ...] = ()
    """The modules the model holds (`held_modules`): reasoned on, never checked."""

    def graph_checks(self, graph: CheckedGraph) -> GraphChecks:
        questions = tuple(self.question_checks[graph])
        named = {question.test_data for question in questions}
        return GraphChecks(
            shapes_checks=tuple(self.shapes_checks[graph]),
            competency_question_checks=questions,
            test_data_checks=tuple(check for check in self.test_data if check.check_id in named),
            derivation_rules=self.derivation_rules if graph is CheckedGraph.MODEL else (),
        )

    def model_request(
        self,
        *,
        library_checks: GraphChecks | None = None,
        context_graphs: tuple[ContextGraph, ...] = (),
        shipped_terms_vocabulary: bool = True,
    ) -> CheckRequest:
        """The model's request: the version's own checks, then its libraries' model checks.
        `shipped_terms_vocabulary` is False where the version's own modules hold a version of
        DMW's terms vocabulary under development, so the release can't mask its draft; when
        True, the shipped terms vocabulary is held beside the model (reasoned on, never
        checked)."""
        checks = self.graph_checks(CheckedGraph.MODEL)
        # Test data only process questions are asked over is the process graph's (PG-4), not
        # the data model's: the model's shapes would check it.
        process_data = self.graph_checks(CheckedGraph.PROCESS).test_data_checks
        test_data = tuple(
            check
            for check in self.test_data
            if check not in process_data or check in checks.test_data_checks
        )
        if library_checks is not None:
            checks = checks + library_checks
            test_data = (*test_data, *library_checks.test_data_checks)
        shipped_terms = (
            (RdfGraphSource(name=DMW_TERMS_VOCABULARY_NAME, turtle=DMW_TERMS_TURTLE),)
            if shipped_terms_vocabulary
            else ()
        )
        return CheckRequest(
            model=self.model,
            data=self.data,
            shapes_checks=checks.shapes_checks,
            competency_question_checks=checks.competency_question_checks,
            run_consistency_checks=True,
            context_graphs=context_graphs,
            test_data_checks=test_data,
            derivation_rules=checks.derivation_rules,
            held=(*self.held, *shipped_terms),
        )


@dataclass(frozen=True, slots=True)
class GraphChecks:
    """The shapes and questions for one checked graph (model or process) at one version."""

    shapes_checks: tuple[ShapesCheck, ...]
    competency_question_checks: tuple[CompetencyQuestionCheck, ...]
    test_data_checks: tuple[TestDataCheck, ...] = ()
    """The test data its questions are asked over (X-05), by their exact check IDs: what a
    question needs travels with it into a project that pins the library."""
    derivation_rules: tuple[DerivationRule, ...] = ()
    """The model's derivation rules (DR-1): a pinned library's run in every project that pins
    it, after the project's own."""

    def __bool__(self) -> bool:
        return bool(self.shapes_checks or self.competency_question_checks)

    def __add__(self, other: GraphChecks) -> GraphChecks:
        """Both sets of checks: a project's own and a pinned library's (PG-5)."""
        return GraphChecks(
            shapes_checks=(*self.shapes_checks, *other.shapes_checks),
            competency_question_checks=(
                *self.competency_question_checks,
                *other.competency_question_checks,
            ),
            test_data_checks=(*self.test_data_checks, *other.test_data_checks),
            derivation_rules=(*self.derivation_rules, *other.derivation_rules),
        )


def check_key(check_id: str) -> ItemId | str:
    """The item a check is about, or the check ID itself for the engine's own checks: a new
    version of a checked item is still the same check, at a change set's base and head."""
    try:
        return VersionRef.parse(check_id).item_id
    except DmwError:
        return check_id


def check_request_for(  # noqa: PLR0913 - the version and what its request holds
    store: VersionStore,
    commit: GitObjectId,
    *,
    library_checks: GraphChecks | None = None,
    context_graphs: tuple[ContextGraph, ...] = (),
    shipped_terms_vocabulary: bool = True,
    repositories: Mapping[str, str] | None = None,
) -> CheckRequest:
    """The model's request at `commit` (`VersionChecks.model_request`); `repositories` are
    the version's pins (`version_checks`)."""
    return version_checks_at(store, commit, repositories).model_request(
        library_checks=library_checks,
        context_graphs=context_graphs,
        shipped_terms_vocabulary=shipped_terms_vocabulary,
    )


def checks_for(store: VersionStore, commit: GitObjectId, graph: CheckedGraph) -> GraphChecks:
    """The shapes and questions a version holds for `graph`."""
    return version_checks_at(store, commit).graph_checks(graph)


def process_check_request(
    checks: GraphChecks,
    model: tuple[RdfGraphSource, ...],
    process_graph: bytes,
    change_context: bytes,
) -> CheckRequest:
    """The process graph's request; `model` is the pinned closure's core and process
    extensions (`ModelClosure.process_sources`). Both graphs are canonical N-Triples, which
    is Turtle. A question that names test data is asked over the model and that data only
    (X-05), so its expected result holds in every project that pins its library."""
    return CheckRequest(
        model=model,
        data=(
            RdfGraphSource(name=PROCESS_GRAPH_SOURCE, turtle=process_graph),
            RdfGraphSource(name=CHANGE_CONTEXT_SOURCE, turtle=change_context),
        ),
        shapes_checks=checks.shapes_checks,
        competency_question_checks=checks.competency_question_checks,
        run_consistency_checks=True,
        test_data_checks=checks.test_data_checks,
    )


def process_report(report: CheckReport) -> CheckReport:
    """The report of `process_check_request` as a check run keeps it: its consistency results
    as `process:consistency` and `process:unsatisfiable_classes`, its items' as they are."""
    return replace(
        report,
        results=tuple(
            replace(result, check_id=_PROCESS_REASONING_CHECK_IDS[result.check_id])
            if result.check_id in _PROCESS_REASONING_CHECK_IDS
            else result
            for result in report.results
        ),
    )


def _inference(graph: CheckedGraph, declared: InferenceMode) -> InferenceMode:
    """What a check sees. Process shapes and questions always see the OWL 2 RL closure (F72):
    the process graph states only each node's own class (VR-7), so a check of the graph as
    written would miss every superclass. A stored `none` on a process item, as older
    versions have, is not an option any more; the model's checks keep their own choice."""
    return InferenceMode.OWL_2_RL if graph is CheckedGraph.PROCESS else declared


def version_checks_at(
    store: VersionStore, commit: GitObjectId, repositories: Mapping[str, str] | None = None
) -> VersionChecks:
    """The checks of the version at `commit`, reading only the item files they need."""
    return version_checks(
        (
            CheckedItemFile(
                kind=item_file.location.kind,
                item_id=item_file.location.item_id,
                reference=str(
                    VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
                ),
                content=required_blob(store, item_file.file.blob),
            )
            for item_file in list_item_files(store, commit)
            if item_file.location.kind in CHECKED_ITEM_KINDS
        ),
        repositories,
    )


def version_checks(
    items: Iterable[CheckedItemFile], repositories: Mapping[str, str] | None = None
) -> VersionChecks:
    """The checks of a version with these item files; files of other kinds are ignored.
    `repositories` names the repository each pinned module item comes from, by item ID (the
    version's upstream pins); the modules they make held are reasoned on, never checked."""
    model: dict[str, RdfGraphSource] = {}
    data: list[RdfGraphSource] = []
    test_data: dict[str, TestDataCheck] = {}
    """By item ID, so a question finds the test data it names."""
    shapes_checks: dict[CheckedGraph, list[ShapesCheck]] = {graph: [] for graph in CheckedGraph}
    questions: list[tuple[str, CompetencyQuestionContent]] = []
    rules: list[tuple[str, DerivationRule]] = []
    for item in items:
        reference, content = item.reference, item.content
        match item.kind:
            case ProjectItemKind.ONTOLOGY_MODULE:
                if read_rdf_item_header(content).graph is not CheckedGraph.PROCESS:
                    model[str(item.item_id)] = RdfGraphSource(name=reference, turtle=content)
            case ProjectItemKind.SHAPES:
                header = read_rdf_item_header(content)
                graph = header.graph or CheckedGraph.MODEL
                shapes_checks[graph].append(
                    ShapesCheck(
                        check_id=reference,
                        shapes=RdfGraphSource(name=reference, turtle=content),
                        inference=_inference(graph, header.inference or InferenceMode.NONE),
                        title=header.name,
                        recorded_shapes=header.recorded_shapes,
                    )
                )
            case ProjectItemKind.FEW_SHOT_EXAMPLE:
                example = parse_few_shot_example(content).content
                source = RdfGraphSource(name=reference, turtle=example.output_turtle.encode())
                if example.expected_violations is None:
                    data.append(source)
                else:
                    test_data[str(item.item_id)] = TestDataCheck(
                        check_id=reference,
                        title=example.name,
                        data=source,
                        expected_violations=tuple(
                            ShapeViolation(focus=violation.focus, rule=violation.rule)
                            for violation in example.expected_violations
                        ),
                    )
            case ProjectItemKind.COMPETENCY_QUESTION:
                questions.append((reference, parse_competency_question(content).content))
            case ProjectItemKind.DERIVATION_RULE:
                rule = parse_derivation_rule(content).content
                rules.append((rule.name, DerivationRule(name=reference, construct=rule.sparql)))
            case _:
                pass
    question_checks: dict[CheckedGraph, list[CompetencyQuestionCheck]] = {
        graph: [] for graph in CheckedGraph
    }
    for reference, question in questions:
        question_checks[question.graph].append(_question_check(reference, question, test_data))
    held = _held(model, repositories or {})
    return VersionChecks(
        model=tuple(source for item_id, source in model.items() if item_id not in held),
        data=tuple(data),
        test_data=tuple(test_data.values()),
        shapes_checks=shapes_checks,
        question_checks=question_checks,
        derivation_rules=tuple(
            rule for _, rule in sorted(rules, key=lambda named: (named[0], named[1].name))
        ),
        held=tuple(source for item_id, source in model.items() if item_id in held),
    )


def _held(modules: Mapping[str, RdfGraphSource], repositories: Mapping[str, str]) -> frozenset[str]:
    """`held_modules` of the model's modules. Without pins every module is the project's own,
    so nothing is parsed."""
    if not repositories or not any(b"imports" in source.turtle for source in modules.values()):
        return frozenset()
    syntax = OxigraphRdfSyntax()
    return held_modules(
        {
            item_id: syntax.parse_turtle(
                source.turtle, maximum_triples=_MAXIMUM_MODULE_TRIPLES
            ).triples
            for item_id, source in modules.items()
        },
        repositories,
    )


def _question_check(
    reference: str, question: CompetencyQuestionContent, test_data: dict[str, TestDataCheck]
) -> CompetencyQuestionCheck:
    """Every question is a check, with a query or not: the engine says it is not checked
    (H-01). Named test data the version lacks, or an example without expected violations,
    stays named by its item ID, so the engine reports the question cannot run on it."""
    named = question.test_data
    return CompetencyQuestionCheck(
        check_id=reference,
        title=question.question,
        query=question.sparql,
        expected=(
            question.expected_result.to_expected_answer()
            if question.expected_result is not None
            else None
        ),
        inference=_inference(question.graph, question.inference),
        test_data=(
            None if named is None else test_data[named].check_id if named in test_data else named
        ),
    )
