"""The base process shapes (PS-1 to PS-13) and questions (PCQ-1 to PCQ-7, PCQ-9) of the seed's
library part, each on a passing and a failing fictional case, through the real request
builder and check engine (process-governance.md PG-3, PG-4, Testing)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import (
    ProcessGraphInput,
    change_context,
    process_graph,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import AgentStepDefinition, HumanStepDefinition, StepContent
from dmw.content.process.tools import ModelUse
from dmw.content.process.workflows import (
    InputBinding,
    SequenceStructure,
    StepStart,
    StepUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.project.check_requests import GraphChecks, process_check_request
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckStatus,
    CompetencyQuestionCheck,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.seed.annual_reports_files import loaded_items
from tests.seed.seed_files import seed_items

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.kernel.checks import CheckReport, CheckResult
    from dmw.kernel.config import DmwSettings

LIBRARY: Final = Path(__file__).resolve().parents[3] / "seed" / "library" / "items"
SHAPES_ID: Final = "shapes"
RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
IRIS: Final = InstanceIris("http://dmw.test/id")
HEAD: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
PROJECT: Final = ProjectId.generate()
CURATOR: Final = UserId.generate()
EVERY_KIND_CURATED: Final = {kind: frozenset({CURATOR}) for kind in PROCESS_ITEM_KINDS}
_blobs = iter(range(1, 10_000))


def _questions() -> tuple[CompetencyQuestionCheck, ...]:
    checks = []
    for path in sorted((LIBRARY / "competency-questions").glob("*.json")):
        question = parse_competency_question(path.read_bytes()).content
        assert question.sparql is not None
        checks.append(
            CompetencyQuestionCheck(
                check_id=path.stem[:5],
                query=question.sparql,
                expected=(
                    question.expected_result.to_expected_answer()
                    if question.expected_result is not None
                    else None
                ),
                inference=question.inference,
            )
        )
    return tuple(checks)


CHECKS: Final = GraphChecks(
    shapes_checks=(
        ShapesCheck(
            SHAPES_ID,
            RdfGraphSource(SHAPES_ID, (LIBRARY / "shapes" / "dmw-process-shapes.ttl").read_bytes()),
            InferenceMode.NONE,
        ),
    ),
    competency_question_checks=_questions(),
)


def _seed() -> list[ProcessItemVersion]:
    return [
        item.version
        for item in seed_items()
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    ]


def _new(content: ProcessContent, item_id: ItemId | None = None) -> ProcessItemVersion:
    blob = GitObjectId(f"{next(_blobs):040x}")
    return ProcessItemVersion(
        reference=VersionRef(item_id=item_id or ItemId.generate(), version=blob), content=content
    )


def _seed_of(definition_type: type) -> ProcessItemVersion:
    return next(
        version
        for version in _seed()
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, definition_type)
    )


def _prompt(description: str | None, lifecycle: ItemLifecycle | None = None) -> ProcessItemVersion:
    return _new(
        PromptContent(
            kind="prompt",
            name="Fictional prompt",
            text="Read {document}.\n",
            description=description,
            lifecycle=lifecycle,
        )
    )


def _step_pinning(prompt: ProcessItemVersion) -> ProcessItemVersion:
    agent = _seed_of(AgentStepDefinition)
    assert isinstance(agent.content, StepContent)
    definition = agent.content.definition.model_copy(update={"prompt": str(prompt.reference)})
    return _new(agent.content.model_copy(update={"definition": definition}))


def _graph(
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
            curators=curators if curators is not None else EVERY_KIND_CURATED,
        ),
        IRIS,
    )


async def _report(
    settings: DmwSettings, graph: bytes, touched: list[ProcessItemVersion] | None = None
) -> CheckReport:
    context = change_context([version.reference for version in touched or []], HEAD, IRIS)
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        return await engine.run_checks(process_check_request(CHECKS, graph, context))
    finally:
        await engine.stop()


def _result(report: CheckReport, check_id: str) -> CheckResult:
    return next(result for result in report.results if result.check_id == check_id)


def _findings(
    report: CheckReport, rule: str, version: ProcessItemVersion | None = None
) -> list[str]:
    """`violation`/`warning` of the shapes' findings of one PS rule, about `version`."""
    focus = None if version is None else f"<{IRIS.item_version(version.reference).value}>"
    focus_item = None if version is None else f"<{IRIS.item(version.reference.item_id).value}>"
    return [
        finding.severity.value
        for finding in _result(report, SHAPES_ID).findings
        if finding.message.startswith(f"{rule}:")
        and (focus is None or finding.focus in {focus, focus_item})
    ]


@pytest.mark.asyncio
async def test_the_seed_example_breaks_no_process_shape(
    settings: DmwSettings,
) -> None:
    report = await _report(settings, _graph(_seed()))
    shapes = _result(report, SHAPES_ID)
    violated = {
        finding.message.split(":")[0]
        for finding in shapes.findings
        if finding.severity.value == "violation"
    }
    assert violated == set(), "every seed item has a one-sentence description (PS-1)"
    for question in ("pcq-2", "pcq-3", "pcq-5"):
        assert _result(report, question).status is CheckStatus.PASSED, question
    assert _result(report, "pcq-2").solution_count
    assert _result(report, "pcq-1").solution_count
    assert _result(report, "pcq-6").solution_count


@pytest.mark.asyncio
async def test_ps1_wants_one_short_sentence(settings: DmwSettings) -> None:
    good = _prompt("Asks for the entities of one fictional entry.")
    missing = _prompt(None)
    two = _prompt("Asks for entities. Then it asks for places.")
    report = await _report(settings, _graph([good, missing, two, _step_pinning(good)]))
    assert _findings(report, "PS-1", good) == []
    assert _findings(report, "PS-1", missing) == ["violation"]
    assert _findings(report, "PS-1", two) == ["violation"]


@pytest.mark.asyncio
async def test_ps2_a_workflow_gives_something(settings: DmwSettings) -> None:
    review = _seed_of(HumanStepDefinition)
    giving_nothing = _new(
        WorkflowContent(
            kind="workflow",
            name="Look at an entry",
            description="Shows one fictional entry to a person.",
            structure=SequenceStructure(kind="sequence"),
            steps=(
                StepUse(
                    key="look",
                    step=str(review.reference),
                    role=WorkflowRole.MAIN,
                    start=StepStart.ON_REQUEST,
                    input_bindings={},
                ),
            ),
            exports={},
            derived_from=None,
        )
    )
    report = await _report(settings, _graph([*_seed(), giving_nothing]))
    assert _findings(report, "PS-2", giving_nothing) == ["violation"]
    seed_workflows = [v for v in _seed() if v.kind is ProjectItemKind.WORKFLOW]
    assert all(_findings(report, "PS-2", workflow) != ["violation"] for workflow in seed_workflows)


@pytest.mark.asyncio
async def test_ps4_and_ps11_keep_libraries_independent_of_projects(settings: DmwSettings) -> None:
    library = ProjectId.generate()
    project_prompt = _prompt("Asks for entities.")
    library_step = _step_pinning(project_prompt)
    graph = (
        _graph([library_step], project=library)
        + _graph([project_prompt])
        + f"<{IRIS.project(library).value}> {RDF_TYPE} <{DMWP.term('Library').value}> .\n".encode()
    )
    report = await _report(settings, graph)
    assert "violation" in _findings(report, "PS-11", library_step)
    assert "violation" in _findings(report, "PS-4", library_step)
    assert _findings(report, "PS-11", project_prompt) == []


@pytest.mark.asyncio
async def test_ps5_names_are_sentence_case(settings: DmwSettings) -> None:
    workflow = next(v for v in _seed() if v.kind is ProjectItemKind.WORKFLOW)
    lowercase = _new(workflow.content.model_copy(update={"name": "annotate an entry"}))
    report = await _report(settings, _graph([workflow, lowercase]))
    assert _findings(report, "PS-5", lowercase) == ["warning"]
    assert _findings(report, "PS-5", workflow) == []


@pytest.mark.asyncio
async def test_ps6_finds_orphans(settings: DmwSettings) -> None:
    used = _prompt("Asks for entities.")
    orphan = _prompt("Asks for nothing anyone uses.")
    ended = _prompt(
        "Asked for entities.",
        ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none"),
    )
    report = await _report(settings, _graph([used, orphan, ended, _step_pinning(used)]))
    assert _findings(report, "PS-6", orphan) == ["warning"]
    assert _findings(report, "PS-6", used) == []
    assert _findings(report, "PS-6", ended) == []


def _markdown(
    name: str,
    derived_from: tuple[ProcessItemVersion, ...] = (),
    lifecycle: ItemLifecycle | None = None,
) -> ProcessItemVersion:
    return _new(
        ArtifactContent(
            kind="artifact",
            name=name,
            description="A fictional file.",
            media_type=ArtifactMediaType.MARKDOWN,
            schema="markdown",
            derived_from=tuple(str(source.reference) for source in derived_from),
            content="# Fictional\n",
            lifecycle=lifecycle,
        )
    )


@pytest.mark.asyncio
async def test_ps6_counts_derivations_and_leaves_out_a_runs_reviewed_annotations(
    settings: DmwSettings,
) -> None:
    taxonomy = _markdown("Fictional taxonomy")
    descriptor = _markdown("Fictional descriptor", derived_from=(taxonomy,))
    old_file = _markdown("Fictional old file")
    ended = ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none")
    from_old_file = _markdown("Fictional old descriptor", (old_file,), ended)
    annotations = _new(
        ArtifactContent(
            kind="artifact",
            name="Annotations of fictional-1",
            description="The reviewed annotations of a fictional entry from its run.",
            media_type=ArtifactMediaType.JSON,
            schema=ANNOTATION_SET_SCHEMA,
            derived_from=(),
            content={"annotations": []},
        )
    )
    versions = [taxonomy, descriptor, old_file, from_old_file, annotations]
    report = await _report(settings, _graph(versions))
    assert _findings(report, "PS-6", taxonomy) == []
    assert _findings(report, "PS-6", annotations) == []
    assert _findings(report, "PS-6", old_file) == ["warning"]
    assert _findings(report, "PS-6", descriptor) == ["warning"]


@pytest.mark.asyncio
async def test_ps7_pins_follow_the_lifecycle(settings: DmwSettings) -> None:
    replacement = _prompt("Asks for entities.")
    deprecated = _prompt(
        "Asked for entities.",
        ItemLifecycle(
            state=LifecycleState.DEPRECATED,
            reason="Fictional: split in two.",
            replaced_by=str(replacement.reference.item_id),
        ),
    )
    touched_step = _step_pinning(deprecated)
    untouched_step = _step_pinning(deprecated)
    graph = _graph([replacement, deprecated, touched_step, untouched_step])
    report = await _report(settings, graph, touched=[touched_step])
    assert _findings(report, "PS-7", touched_step) == ["violation"]
    assert _findings(report, "PS-7", untouched_step) == ["warning"]
    assert _findings(report, "PS-8", deprecated) == []
    migrations = _result(report, "pcq-4")
    assert migrations.status is CheckStatus.PASSED
    assert migrations.solution_count == 2


@pytest.mark.asyncio
async def test_ps8_a_deprecated_item_says_why_and_what_replaces_it(settings: DmwSettings) -> None:
    silent = _prompt("Asked for entities.", ItemLifecycle(state=LifecycleState.DEPRECATED))
    explicit = _prompt(
        "Asked for places.",
        ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none"),
    )
    report = await _report(settings, _graph([silent, explicit]))
    assert _findings(report, "PS-8", silent) == ["violation"]
    assert _findings(report, "PS-8", explicit) == []


@pytest.mark.asyncio
async def test_ps10_flags_exact_copies(settings: DmwSettings) -> None:
    original = _prompt("Asks for entities.")
    copy = _new(original.content.model_copy(update={"name": "Fictional copy"}))
    other = _prompt("Asks for places.")
    report = await _report(settings, _graph([original, copy, other]))
    assert _findings(report, "PS-10", copy) == ["warning"]
    assert _findings(report, "PS-10", other) == []


@pytest.mark.asyncio
async def test_ps12_and_pcq3_want_a_curator_for_every_item(settings: DmwSettings) -> None:
    prompt = _prompt("Asks for entities.")
    curated = await _report(settings, _graph([prompt]))
    uncurated = await _report(settings, _graph([prompt], curators={}))
    assert _findings(curated, "PS-12") == []
    assert _findings(uncurated, "PS-12") == ["warning"]
    assert _result(curated, "pcq-3").status is CheckStatus.PASSED
    assert _result(uncurated, "pcq-3").status is CheckStatus.FAILED


@pytest.mark.asyncio
async def test_pcq7_lists_the_tools_that_call_a_model(settings: DmwSettings) -> None:
    tool = next(v for v in _seed() if v.kind is ProjectItemKind.TOOL)
    embedding = _new(tool.content.model_copy(update={"model_use": ModelUse.EMBEDDING}))
    report = await _report(settings, _graph([tool, embedding]))
    result = _result(report, "pcq-7")
    assert result.status is CheckStatus.PASSED
    assert result.solution_count == 1


@pytest.mark.asyncio
async def test_ps7_flags_a_pin_of_a_withdrawn_item(settings: DmwSettings) -> None:
    withdrawn = _prompt(
        "Asked for entities.",
        ItemLifecycle(state=LifecycleState.WITHDRAWN, reason="Fictional: it is unsafe."),
    )
    step = _step_pinning(withdrawn)
    report = await _report(settings, _graph([withdrawn, step]), touched=[step])
    assert _findings(report, "PS-7", step) == ["violation"]


@pytest.mark.asyncio
async def test_pcq9_lists_the_results_of_a_withdrawn_item_for_re_review(
    settings: DmwSettings,
) -> None:
    tool = next(v for v in _seed() if v.kind is ProjectItemKind.TOOL)
    withdrawn = _new(
        tool.content.model_copy(
            update={
                "lifecycle": ItemLifecycle(
                    state=LifecycleState.WITHDRAWN, reason="Fictional: it writes wrong maps."
                )
            }
        ),
        item_id=tool.reference.item_id,
    )
    made_from_it = _new(
        ArtifactContent.model_validate(
            {
                "kind": "artifact",
                "name": "Fictional map",
                "media_type": "text/markdown",
                "schema": "markdown",
                "derived_from": [str(tool.reference)],
                "content": "# Map\n",
                "description": "A map the withdrawn tool made.",
            }
        )
    )
    untouched = _prompt("Asks for entities.")
    graph = _graph([withdrawn, made_from_it, untouched, _step_pinning(untouched)])
    report = await _report(settings, graph)
    assert _result(report, "pcq-9").solution_count == 1

    store = pyoxigraph.Store()
    store.load(graph, pyoxigraph.RdfFormat.N_TRIPLES)
    question = parse_competency_question(
        (LIBRARY / "competency-questions" / "pcq-9-results-of-withdrawn-items.json").read_bytes()
    ).content
    assert question.sparql is not None
    rows = [
        (row["result"].value, row["withdrawn"].value, row["reason"].value)
        for row in store.query(question.sparql, use_default_graph_as_union=True)  # type: ignore[union-attr]
    ]
    assert rows == [
        (
            IRIS.item(made_from_it.reference.item_id).value,
            IRIS.item(tool.reference.item_id).value,
            "Fictional: it writes wrong maps.",
        )
    ]


@pytest.mark.asyncio
async def test_ps13_an_ontology_proposal_takes_term_candidates(settings: DmwSettings) -> None:
    library = [
        item.version
        for item in loaded_items(LIBRARY)
        if isinstance(item.version, ProcessItemVersion) and item.kind in PROCESS_ITEM_KINDS
    ]
    modelling = next(
        version
        for version in library
        if isinstance(version.content, WorkflowContent)
        and version.content.name == "Modelling mode: annotate and model"
    )
    assert isinstance(modelling.content, WorkflowContent)
    steps = tuple(
        use.model_copy(
            update={
                "input_bindings": {
                    **use.input_bindings,
                    "candidates": InputBinding(from_step="review_annotations", part="comment"),
                }
            }
        )
        if use.key == "propose" and isinstance(use, StepUse)
        else use
        for use in modelling.content.steps
    )
    without = modelling.content.model_copy(update={"steps": steps})
    touched, untouched = _new(without), _new(without)
    report = await _report(settings, _graph([*library, touched, untouched]), touched=[touched])
    assert _findings(report, "PS-13", touched) == ["violation"]
    assert _findings(report, "PS-13", untouched) == ["warning"]
    assert _findings(report, "PS-13", modelling) == []
    # Reference vocabularies are reference for new terms only (TA-5): importing pinned
    # upstream modules, and the process assistant fed no required input, are left out.
    for name in ("Import pinned ontology modules", "Improve this process"):
        workflow = next(
            version
            for version in library
            if isinstance(version.content, WorkflowContent) and version.content.name == name
        )
        assert _findings(report, "PS-13", workflow) == []
