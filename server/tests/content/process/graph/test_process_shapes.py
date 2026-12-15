"""The base process shapes (PS-1 to PS-13) and questions (PCQ-1 to PCQ-3, PCQ-5 to
PCQ-7) of the seed's library part on the items and Workflows themselves, each on a
passing and a failing fictional case, through the real request builder and check engine
(process-governance.md PG-3, PG-4, Testing). The lifecycle's shapes and questions are in
`test_lifecycle_shapes.py`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import (
    ANNOTATION_SET_SCHEMA,
    ArtifactContent,
    ArtifactMediaType,
)
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.process.steps import HumanStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ModelUse
from dmw.content.process.workflows import (
    InputBinding,
    SequenceStructure,
    StepStart,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.checks import CheckStatus
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.graph.process_shape_cases import (
    IRIS,
    RDF_TYPE,
    SHAPES_ID,
    fictional_prompt,
    findings_of,
    graph_of,
    library_versions,
    messages_about,
    new_version,
    report_on,
    result_of,
    seed_step,
    seed_versions,
    step_pinning,
)

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings


@pytest.mark.asyncio
async def test_the_seed_example_breaks_no_process_shape(
    settings: DmwSettings,
) -> None:
    report = await report_on(
        settings, graph_of(seed_versions()), questions=("pcq-1", "pcq-2", "pcq-3", "pcq-5", "pcq-6")
    )
    shapes = result_of(report, SHAPES_ID)
    violated = {
        finding.message.split(":")[0]
        for finding in shapes.findings
        if finding.severity.value == "violation"
    }
    assert violated == set(), "every seed item has a one-sentence description (PS-1)"
    for question in ("pcq-3", "pcq-5"):
        assert result_of(report, question).status is CheckStatus.PASSED, question
    # PG-4: over a graph other than its test data a question is asked, not checked (H-01);
    # its count stays.
    for question in ("pcq-1", "pcq-2", "pcq-6"):
        assert result_of(report, question).status is CheckStatus.NOT_CHECKED, question
    assert result_of(report, "pcq-2").solution_count
    assert result_of(report, "pcq-1").solution_count
    assert result_of(report, "pcq-6").solution_count


@pytest.mark.asyncio
async def test_ps1_wants_one_short_sentence(settings: DmwSettings) -> None:
    good = fictional_prompt("Asks for the entities of one fictional entry.")
    missing = fictional_prompt(None)
    two = fictional_prompt("Asks for entities. Then it asks for places.")
    # An older version a step still pins: the graph names it, it does not describe it.
    older = ProcessItemVersion(
        reference=VersionRef(item_id=good.reference.item_id, version=GitObjectId("5" * 40)),
        content=good.content,
    )
    versions = [good, missing, two, step_pinning(good), step_pinning(older)]
    report = await report_on(settings, graph_of(versions))
    assert findings_of(report, "PS-1", good) == []
    assert findings_of(report, "PS-1", missing) == ["violation"]
    assert findings_of(report, "PS-1", two) == ["violation"]
    assert findings_of(report, "PS-1", older) == []


@pytest.mark.asyncio
async def test_ps2_a_top_level_workflow_giving_nothing_is_a_warning(settings: DmwSettings) -> None:
    """A top-level Workflow that exports and proposes nothing still runs and its Run keeps every
    step's output, so a person's first process schema merges (DMW's orchestrator, 14 Dec)."""
    review = seed_step(HumanStepDefinition)
    giving_nothing = new_version(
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
    report = await report_on(settings, graph_of([*seed_versions(), giving_nothing]))
    assert findings_of(report, "PS-2", giving_nothing) == ["warning"]
    seed_workflows = [v for v in seed_versions() if v.kind is ProjectItemKind.WORKFLOW]
    assert all(
        findings_of(report, "PS-2", workflow) != ["violation"] for workflow in seed_workflows
    )


@pytest.mark.asyncio
async def test_ps2_a_sub_workflow_exports_something(settings: DmwSettings) -> None:
    review = seed_step(HumanStepDefinition)
    look = StepUse(
        key="look",
        step=str(review.reference),
        role=WorkflowRole.MAIN,
        start=StepStart.ON_REQUEST,
        input_bindings={},
    )
    inner = new_version(
        WorkflowContent(
            kind="workflow",
            name="Look at an entry",
            description="Shows one fictional entry to a person.",
            structure=SequenceStructure(kind="sequence"),
            steps=(look,),
            exports={},
            derived_from=None,
        )
    )
    outer = new_version(
        WorkflowContent(
            kind="workflow",
            name="Look twice",
            description="Shows one fictional entry, then shows it again.",
            structure=SequenceStructure(kind="sequence"),
            steps=(
                look,
                SubWorkflowUse(key="again", workflow=str(inner.reference), role=WorkflowRole.MAIN),
            ),
            exports={},
            derived_from=None,
        )
    )
    report = await report_on(settings, graph_of([*seed_versions(), inner, outer]))
    assert messages_about(report, inner) == [
        "PS-2: this Workflow runs as a sub-workflow but exports nothing."
    ]


@pytest.mark.asyncio
async def test_ps2_warns_of_a_tool_output_nobody_uses(settings: DmwSettings) -> None:
    library = library_versions()
    finding = next(
        version
        for version in library
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, ToolStepDefinition)
        and version.content.definition.propose is None
        and isinstance(version.content.definition.tool_reference, VersionRef)
    )
    alone = new_version(
        WorkflowContent(
            kind="workflow",
            name="Find terms and drop them",
            description="Runs one fictional tool step and uses none of its outputs.",
            structure=SequenceStructure(kind="sequence"),
            steps=(
                StepUse(
                    key="find",
                    step=str(finding.reference),
                    role=WorkflowRole.MAIN,
                    start=StepStart.ON_REQUEST,
                    input_bindings={},
                ),
            ),
            exports={},
            derived_from=None,
        )
    )
    report = await report_on(settings, graph_of([*library, alone]))
    unused = [
        finding.severity.value
        for finding in result_of(report, SHAPES_ID).findings
        if finding.message.startswith("PS-2: the tool output")
        and finding.focus == f"<{IRIS.item_version(alone.reference).value}>"
    ]
    assert unused
    assert set(unused) == {"warning"}


@pytest.mark.asyncio
async def test_ps15_warns_of_a_workflow_without_a_main_step(settings: DmwSettings) -> None:
    review = seed_step(HumanStepDefinition)

    def looking(role: WorkflowRole) -> ProcessItemVersion:
        return new_version(
            WorkflowContent(
                kind="workflow",
                name=f"Look at an entry as {role.value}",
                description="Shows one fictional entry to a person.",
                structure=SequenceStructure(kind="sequence"),
                steps=(
                    StepUse(
                        key="look",
                        step=str(review.reference),
                        role=role,
                        start=StepStart.AUTOMATIC,
                        input_bindings={},
                    ),
                ),
                exports={},
                derived_from=None,
            )
        )

    inputs_only, with_main = looking(WorkflowRole.INPUT), looking(WorkflowRole.MAIN)
    report = await report_on(settings, graph_of([*library_versions(), inputs_only, with_main]))
    assert findings_of(report, "PS-15", inputs_only) == ["warning"]
    assert findings_of(report, "PS-15", with_main) == []
    library_workflows = [v for v in library_versions() if v.kind is ProjectItemKind.WORKFLOW]
    assert all(findings_of(report, "PS-15", workflow) == [] for workflow in library_workflows)


_EX, _PPLAN = "https://dmw.example.org/", "http://purl.org/net/p-plan#"
PLACED_DEFINITIONS = "".join(
    f"<{_EX}{subject}> {predicate} <{value}> .\n"
    for subject, predicate, value in (
        ("def1", RDF_TYPE, f"{PROCESS_NAMESPACE}AgentStepDefinition"),
        ("def1", f"<{_PPLAN}hasInputVar>", f"{_EX}var1"),
        ("def2", RDF_TYPE, f"{PROCESS_NAMESPACE}ToolStepDefinition"),
        ("def2", f"<{_PPLAN}isStepOfPlan>", f"{_EX}wf1"),
        ("def3", RDF_TYPE, f"{PROCESS_NAMESPACE}HumanStepDefinition"),
        ("def3", f"<{_PPLAN}isPrecededBy>", f"{_EX}def1"),
    )
).encode()
"""Three step definitions modelled as placements (ESWC review round 3, B1): one with a step's
input variable, one as a step of a plan, one after another step (P-Plan spells it
isPrecededBy)."""


@pytest.mark.asyncio
async def test_ps16_reports_a_definition_modelled_as_a_placement(settings: DmwSettings) -> None:
    """The ontology's disjointness of item versions and p-plan:Step needs P-Plan's domain axioms,
    which DMW's checks do not load; PS-16 catches the mistake without them, and the library's
    real placements, which are workflow steps, break nothing."""
    library = graph_of(library_versions())

    clean = await report_on(settings, library)
    broken = await report_on(settings, library + PLACED_DEFINITIONS)

    assert findings_of(clean, "PS-16") == []
    assert sorted(
        (finding.focus, finding.severity.value)
        for finding in result_of(broken, SHAPES_ID).findings
        if finding.message.startswith("PS-16:")
        and "a definition was modelled as a placement" in finding.message
    ) == [
        ("<https://dmw.example.org/def1>", "violation"),
        ("<https://dmw.example.org/def2>", "violation"),
        ("<https://dmw.example.org/def3>", "violation"),
    ]


@pytest.mark.asyncio
async def test_ps4_and_ps11_keep_libraries_independent_of_projects(settings: DmwSettings) -> None:
    library = ProjectId.generate()
    project_prompt = fictional_prompt("Asks for entities.")
    library_step = step_pinning(project_prompt)
    graph = (
        graph_of([library_step], project=library)
        + graph_of([project_prompt])
        + f"<{IRIS.project(library).value}> {RDF_TYPE} <{DMWP.term('Library').value}> .\n".encode()
    )
    report = await report_on(settings, graph)
    assert "violation" in findings_of(report, "PS-11", library_step)
    assert "violation" in findings_of(report, "PS-4", library_step)
    assert findings_of(report, "PS-11", project_prompt) == []


@pytest.mark.asyncio
async def test_ps5_names_are_sentence_case(settings: DmwSettings) -> None:
    workflow = next(v for v in seed_versions() if v.kind is ProjectItemKind.WORKFLOW)
    lowercase = new_version(workflow.content.model_copy(update={"name": "annotate an entry"}))
    report = await report_on(settings, graph_of([workflow, lowercase]))
    assert findings_of(report, "PS-5", lowercase) == ["warning"]
    assert findings_of(report, "PS-5", workflow) == []


@pytest.mark.asyncio
async def test_ps6_finds_orphans(settings: DmwSettings) -> None:
    used = fictional_prompt("Asks for entities.")
    orphan = fictional_prompt("Asks for nothing anyone uses.")
    ended = fictional_prompt(
        "Asked for entities.",
        ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none"),
    )
    report = await report_on(settings, graph_of([used, orphan, ended, step_pinning(used)]))
    assert findings_of(report, "PS-6", orphan) == ["warning"]
    assert findings_of(report, "PS-6", used) == []
    assert findings_of(report, "PS-6", ended) == []


def _markdown(
    name: str,
    derived_from: tuple[ProcessItemVersion, ...] = (),
    lifecycle: ItemLifecycle | None = None,
) -> ProcessItemVersion:
    return new_version(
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
    annotations = new_version(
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
    report = await report_on(settings, graph_of(versions))
    assert findings_of(report, "PS-6", taxonomy) == []
    assert findings_of(report, "PS-6", annotations) == []
    assert findings_of(report, "PS-6", old_file) == ["warning"]
    assert findings_of(report, "PS-6", descriptor) == ["warning"]


@pytest.mark.asyncio
async def test_ps10_flags_exact_copies(settings: DmwSettings) -> None:
    original = fictional_prompt("Asks for entities.")
    copy = new_version(original.content.model_copy(update={"name": "Fictional copy"}))
    other = fictional_prompt("Asks for places.")
    report = await report_on(settings, graph_of([original, copy, other]))
    assert findings_of(report, "PS-10", copy) == ["warning"]
    assert findings_of(report, "PS-10", other) == []


@pytest.mark.asyncio
async def test_ps12_and_pcq3_want_a_curator_for_every_item(settings: DmwSettings) -> None:
    prompt = fictional_prompt("Asks for entities.")
    curated = await report_on(settings, graph_of([prompt]), questions=("pcq-3",))
    uncurated = await report_on(settings, graph_of([prompt], curators={}), questions=("pcq-3",))
    assert findings_of(curated, "PS-12") == []
    assert findings_of(uncurated, "PS-12") == ["warning"]
    assert result_of(curated, "pcq-3").status is CheckStatus.PASSED
    assert result_of(uncurated, "pcq-3").status is CheckStatus.FAILED


@pytest.mark.asyncio
async def test_pcq7_lists_the_tools_that_call_a_model(settings: DmwSettings) -> None:
    tool = next(v for v in seed_versions() if v.kind is ProjectItemKind.TOOL)
    embedding = new_version(tool.content.model_copy(update={"model_use": ModelUse.EMBEDDING}))
    report = await report_on(settings, graph_of([tool, embedding]), questions=("pcq-7",))
    result = result_of(report, "pcq-7")
    assert result.status is CheckStatus.NOT_CHECKED
    assert result.solution_count == 1


@pytest.mark.asyncio
async def test_ps13_an_ontology_proposal_takes_term_candidates(settings: DmwSettings) -> None:
    library = library_versions()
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
                    "candidates": InputBinding(from_step="annotation", part="comment"),
                }
            }
        )
        if use.key == "propose" and isinstance(use, StepUse)
        else use
        for use in modelling.content.steps
    )
    without = modelling.content.model_copy(update={"steps": steps})
    touched, untouched = new_version(without), new_version(without)
    report = await report_on(settings, graph_of([*library, touched, untouched]), touched=[touched])
    assert findings_of(report, "PS-13", touched) == ["violation"]
    assert findings_of(report, "PS-13", untouched) == ["warning"]
    assert findings_of(report, "PS-13", modelling) == []
    # Reference vocabularies are reference for new terms only (TA-5): importing pinned
    # upstream modules, and a process change, which proposes no ontology module, are left out.
    for name in ("Import pinned upstream files", "Improve this process"):
        workflow = next(
            version
            for version in library
            if isinstance(version.content, WorkflowContent) and version.content.name == name
        )
        assert findings_of(report, "PS-13", workflow) == []
