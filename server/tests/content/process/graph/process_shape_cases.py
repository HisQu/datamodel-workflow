"""Fictional cases for the base process shapes and questions of the seed's library part:
the seed's process items, fictional prompts and steps, the graph the real writer builds of
them, and the report of the real request builder and check engine on it."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.ontology_core import PACKAGED_CORE
from dmw.content.process.graph.process_graph import (
    ProcessGraphInput,
    change_context,
    process_graph,
)
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.project.check_requests import GraphChecks, process_check_request
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.data import build_check_engine
from dmw.kernel.checks import CompetencyQuestionCheck, InferenceMode, RdfGraphSource, ShapesCheck
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.seed.annual_reports_files import loaded_items
from tests.seed.seed_files import seed_items

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.lifecycle import ItemLifecycle
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.checks import CheckReport, CheckResult
    from dmw.kernel.config import DmwSettings

LIBRARY: Final = Path(__file__).resolve().parents[4] / "seed" / "library" / "items"
SHAPES_ID: Final = "shapes"
SHAPES: Final = (LIBRARY / "shapes" / "dmw-process-shapes.ttl").read_bytes()
RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
IRIS: Final = InstanceIris("http://dmw.test/id")
HEAD: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
PROJECT: Final = ProjectId.generate()
CURATOR: Final = UserId.generate()
EVERY_KIND_CURATED: Final = {kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS}
_blobs = iter(range(1, 10_000))


def _questions(only: tuple[str, ...]) -> tuple[CompetencyQuestionCheck, ...]:
    """The library's questions, asked over the case's graph: a question with test data keeps
    its expected result for that data (`tests/seed/test_library_seed.py`), so here it gives
    its count."""
    checks = []
    for path in sorted((LIBRARY / "competency-questions").glob("*.json")):
        question_id = "-".join(path.stem.split("-")[:2])
        if question_id not in only:
            continue
        question = parse_competency_question(path.read_bytes()).content
        assert question.sparql is not None
        checks.append(
            CompetencyQuestionCheck(
                check_id=question_id,
                title=question_id,
                query=question.sparql,
                expected=(
                    question.expected_result.to_expected_answer()
                    if question.expected_result is not None and question.test_data is None
                    else None
                ),
                inference=question.inference,
            )
        )
    return tuple(checks)


PROCESS_SHAPES: Final = (
    ShapesCheck(
        SHAPES_ID,
        RdfGraphSource(SHAPES_ID, SHAPES),
        read_rdf_item_header(SHAPES).inference or InferenceMode.NONE,
    ),
)


def seed_versions() -> list[ProcessItemVersion]:
    return [
        item.version
        for item in seed_items()
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    ]


def new_version(content: ProcessContent, item_id: ItemId | None = None) -> ProcessItemVersion:
    blob = GitObjectId(f"{next(_blobs):040x}")
    return ProcessItemVersion(
        reference=VersionRef(item_id=item_id or ItemId.generate(), version=blob), content=content
    )


def seed_step(definition_type: type) -> ProcessItemVersion:
    return next(
        version
        for version in seed_versions()
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, definition_type)
    )


def fictional_prompt(
    description: str | None, lifecycle: ItemLifecycle | None = None
) -> ProcessItemVersion:
    return new_version(
        PromptContent(
            kind="prompt",
            name="Fictional prompt",
            text="Read {document}.\n",
            description=description,
            lifecycle=lifecycle,
        )
    )


def step_pinning(prompt: ProcessItemVersion) -> ProcessItemVersion:
    agent = seed_step(AgentStepDefinition)
    assert isinstance(agent.content, StepContent)
    definition = agent.content.definition.model_copy(update={"prompt": str(prompt.reference)})
    return new_version(agent.content.model_copy(update={"definition": definition}))


def graph_of(
    versions: list[ProcessItemVersion],
    *,
    project: ProjectId = PROJECT,
    curators: dict[ProjectItemKind, frozenset[UserId]] | None = None,
) -> bytes:
    return process_graph(
        ProcessGraphInput(
            content_version=HEAD,
            project_id=project,
            versions=tuple(versions),
            types=core_types(),
            curators=curators if curators is not None else EVERY_KIND_CURATED,
        ),
        IRIS,
    )


async def report_on(
    settings: DmwSettings,
    graph: bytes,
    touched: list[ProcessItemVersion] | None = None,
    *,
    questions: tuple[str, ...] = (),
) -> CheckReport:
    context = change_context({version.reference: None for version in touched or []}, HEAD, IRIS)
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        model = (RdfGraphSource(PACKAGED_CORE.reference, PACKAGED_CORE.vocabulary.turtle),)
        checks = GraphChecks(PROCESS_SHAPES, _questions(questions))
        return await engine.run_checks(process_check_request(checks, model, graph, context))
    finally:
        await engine.stop()


def result_of(report: CheckReport, check_id: str) -> CheckResult:
    return next(result for result in report.results if result.check_id == check_id)


def library_versions() -> list[ProcessItemVersion]:
    return [
        item.version
        for item in loaded_items(LIBRARY)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    ]


def messages_about(report: CheckReport, version: ProcessItemVersion) -> list[str]:
    """The shapes' findings about `version`, by message."""
    focus = f"<{IRIS.item_version(version.reference).value}>"
    return sorted(
        finding.message
        for finding in result_of(report, SHAPES_ID).findings
        if finding.focus == focus
    )


def findings_of(
    report: CheckReport, rule: str, version: ProcessItemVersion | None = None
) -> list[str]:
    """`violation`/`warning` of the shapes' findings of one PS rule, about `version`."""
    focus = None if version is None else f"<{IRIS.item_version(version.reference).value}>"
    focus_item = None if version is None else f"<{IRIS.item(version.reference.item_id).value}>"
    return [
        finding.severity.value
        for finding in result_of(report, SHAPES_ID).findings
        if finding.message.startswith(f"{rule}:")
        and (focus is None or finding.focus in {focus, focus_item})
    ]
