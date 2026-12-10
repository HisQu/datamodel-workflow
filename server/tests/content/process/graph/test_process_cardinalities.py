"""The library's exporter cardinality shapes (`dmw-process-cardinalities.ttl`): they hold on
what the real process graph writer builds, and each bites on its broken case (AR-02)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.definition_values import FloatingItemSelector, PinnedItemSelector
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.process.selectors import OntologyTermsSelector
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import parse_tool
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckRequest,
    CheckStatus,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.rdf_vocabularies import SCHEMA, WFDESC
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.graph.process_graph_inputs import checked, seed_versions
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_project_libraries import merged
from tests.threads.process_support import tool_step, use, workflow

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.process.definition_files import ProcessContent
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.config import DmwSettings

CARDINALITIES: Final = (
    Path(__file__).resolve().parents[4]
    / "seed"
    / "library"
    / "items"
    / "shapes"
    / "dmw-process-cardinalities.ttl"
)


@pytest.mark.asyncio
async def test_the_graph_conforms_to_the_cardinality_shapes(settings: DmwSettings) -> None:
    """The library's exporter shapes hold on what the real writer builds, including what it
    only refers to: a pin to an older version, and a binding that reads two items (AR-02)."""
    shapes = RdfGraphSource(name="cardinalities", turtle=CARDINALITIES.read_bytes())
    check = ShapesCheck("cardinalities", shapes, InferenceMode.OWL_2_RL)
    extra = (_older_prompt_pin(), _two_item_binding())
    report = await checked(settings, shapes_checks=(check,), extra=extra)
    (result,) = report.results
    assert result.status is CheckStatus.PASSED, [finding.message for finding in result.findings]


@pytest.mark.asyncio
async def test_a_step_pinning_an_older_tool_version_gets_that_versions_facts(
    settings: DmwSettings, content_module: ContentModule
) -> None:
    """A step keeps its exact pin while the tree moves its tool on, as the library's history
    does: the graph gives the pinned version the name, runtime, model use and interface the
    repository holds, and the step its parameter from it, but no digest and no second
    lifecycle for the item; the graph conforms."""
    project = ProjectId.generate()
    older = parse_tool(TOOL_FILE.encode()).content
    created = await merged(content_module, project, [CreateItem(older)])
    pinned = VersionRef.parse(new_reference(created, ProjectItemKind.TOOL, older.name))
    pinning = await merged(content_module, project, [CreateItem(tool_step(str(pinned)))])
    step = VersionRef.parse(new_reference(pinning, ProjectItemKind.STEP, "Run a fictional tool"))
    ended = ItemLifecycle(state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none")
    newer = older.model_copy(update={"parameters": {}, "lifecycle": ended})
    await merged(content_module, project, [ReplaceItem(pinned.item_id, newer)])
    latest = await content_module.project_content.latest_version(project)

    graph = await content_module.process_graphs.process_graph(latest)

    result = await _cardinalities(settings, graph)
    assert result.status is CheckStatus.PASSED, [finding.message for finding in result.findings]
    iris = InstanceIris(settings.data.identifiers.iri_base)
    tool = iris.item_version(pinned).value
    text = graph.decode()
    assert f'<{tool}> <{SCHEMA["name"].value}> "expand_abbreviations" .' in text
    assert f'<{tool}> <{SCHEMA["runtimePlatform"].value}> "node" .' in text
    model_use = f"<{DMWP.term('hasModelUse').value}> <{DMWP.term('NoneModelUse').value}>"
    assert f"<{tool}> {model_use} ." in text
    parameter = f"<{DMWP.term('toolParameter').value}> <{tool}/parameters/case_sensitive> ."
    assert f"<{tool}> {parameter}" in text
    assert f"<{tool}> <{DMWP.term('contentDigest').value}> " not in text
    step_iri = iris.item_version(step).value
    assert f"<{step_iri}> <{WFDESC['hasInput'].value}> <{step_iri}/inputs/case_sensitive> ." in text
    item = iris.item(pinned.item_id).value
    assert text.count(f"<{item}> <{DMWP.term('lifecycle').value}> ") == 1
    assert f"<{item}> <{DMWP.term('lifecycle').value}> <{DMWP.term('Deprecated').value}> ." in text


@pytest.mark.asyncio
@pytest.mark.parametrize("declared", [False, True], ids=["derived", "explicit"])
async def test_a_workflow_pinning_an_older_tool_step_keeps_its_slot_keys_and_conforms(
    settings: DmwSettings, content_module: ContentModule, *, declared: bool
) -> None:
    """A Workflow keeps its exact pin to an older tool step while the tree holds a newer
    version of that step: the pinned step's slot declarations (derived or explicit) enter the
    graph with their `dmwp:key`, without a content digest, and the cardinality shapes conform."""
    project = ProjectId.generate()
    tool = parse_tool(TOOL_FILE.encode()).content
    created_tool = await merged(content_module, project, [CreateItem(tool)])
    tool_ref = VersionRef.parse(new_reference(created_tool, ProjectItemKind.TOOL, tool.name))
    producer = tool_step(str(tool_ref), name="Prepare fictional text")
    base = tool_step(
        str(tool_ref),
        name="Expand fictional units",
        inputs={"units": {"source": "input", "input": "units"}},
        input_slots={"units": {"accepts": ["text_units"], "required": True}},
    )
    older = (
        base.model_copy(
            update={
                "definition": base.definition.model_copy(
                    update={
                        "declared_inputs": step_declarations(
                            base.definition, tool.interface()
                        ).inputs
                    }
                )
            }
        )
        if declared
        else base
    )
    created_steps = await merged(content_module, project, [CreateItem(producer), CreateItem(older)])
    producer_ref = VersionRef.parse(
        new_reference(created_steps, ProjectItemKind.STEP, producer.name)
    )
    older_ref = VersionRef.parse(new_reference(created_steps, ProjectItemKind.STEP, older.name))
    pipeline = workflow(
        [
            use("prepare", str(producer_ref)),
            use(
                "expand",
                str(older_ref),
                {"units": {"from_step": "prepare", "part": "expanded"}},
            ),
        ]
    )
    await merged(content_module, project, [CreateItem(pipeline)])
    newer = older.model_copy(
        update={"definition": older.definition.model_copy(update={"description": "Newer."})}
    )
    await merged(content_module, project, [ReplaceItem(older_ref.item_id, newer)])
    latest = await content_module.project_content.latest_version(project)

    graph = await content_module.process_graphs.process_graph(latest)

    result = await _cardinalities(settings, graph)
    assert result.status is CheckStatus.PASSED, [finding.message for finding in result.findings]
    iris = InstanceIris(settings.data.identifiers.iri_base)
    older_iri = iris.item_version(older_ref).value
    text = graph.decode()
    assert f"<{older_iri}> <{DMWP.term('hasSlot').value}> <{older_iri}/inputs/units> ." in text
    assert f'<{older_iri}/inputs/units> <{DMWP.term("key").value}> "units" .' in text
    assert f"<{older_iri}> <{WFDESC['hasInput'].value}> <{older_iri}/inputs/units> ." in text
    assert (
        f"<{older_iri}> <{WFDESC['hasInput'].value}> <{older_iri}/inputs/case_sensitive> ." in text
    )
    assert f"<{older_iri}> <{DMWP.term('contentDigest').value}> " not in text


@pytest.mark.asyncio
async def test_each_cardinality_shape_bites_on_its_broken_case(settings: DmwSettings) -> None:
    broken = (Path(__file__).parent / "cardinality_violations.ttl").read_bytes()
    result = await _cardinalities(settings, broken)
    assert {finding.message for finding in result.findings} == {
        "An item the graph describes has its lifecycle state.",
        "An item version is rdf:type the item it is dmwp:versionOf.",
        "An item version's rdf:type item class agrees with its dmwp:versionOf item.",
        "A value type the process ontology or XML Schema names is a data type (a class under "
        "dmwp:Data) or a literal type the ontology lists (V2).",
        "schema:valueRequired and schema:defaultValue belong to inputs only.",
        "A workflow step places exactly one step definition or Workflow version, or is an "
        "abstract step that accepts a class of definitions and places none (ADR-0043 D8).",
        "A definition binding fills exactly one abstract step (ADR-0043 D8).",
        "A definition binding fills one abstract step with exactly one step or Workflow version "
        "(ADR-0043 D8).",
        "A definition binding binds a step definition or a Workflow version.",
        "Among the item versions the graph describes, a Workflow version is derived only from "
        "Workflow versions.",
        "A deprecated, retired or withdrawn item is mirrored as owl:deprecated true.",
        "A project's bindings fill each role with exactly one item.",
        "An input source a selector fills names the selector's format version.",
        "Only an input source a selector fills names a selector format version, with its kind.",
        "A tool parameter's contract names its type: yes or no, a whole number, a number or text.",
        "A workflow step placing a step definition has a start mode; one placing a Workflow has "
        "none (V22).",
        "A tool step runs one tool: an item tool or a built-in tool.",
        "A tool step that proposes a corpus import says how it is applied (D-7).",
        "A tool step that proposes content links the output it proposes, the one its key names "
        "(F26).",
        "A Workflow input fills at most one input, the one its destination names (F26).",
        "A choice condition expects an option the person step it reads offers (F23).",
        "A choice option has one key and its place among the step's options (F23).",
        "A person step asks for one kind of response (W-11).",
        "Only a person step whose response kind is a review (dmwp:ReviewResponseKind) offers a "
        "talk step.",
        "An artifact the graph describes names its media type.",
        "A parameter has at most one label of its own and one in each language.",
        "A parameter has at most one description of its own and one in each language.",
        "A parameter's label is text.",
        "A parameter's description is text.",
        "An abstract step accepts only classes of step definitions or Workflows (ADR-0043 D1).",
        "A definition binding binds a version of a class its abstract step accepts (ADR-0043 D8).",
        "An outcome condition belongs to one Workflow version.",
        "An outcome condition reads one output.",
        "An outcome condition is a check that passes, a change set that is merged or a choice "
        "that is made (W-22).",
        "An outcome condition reads an output of a step its own Workflow places (W-22, "
        "ADR-0043 D7).",
        "An outcome condition reads a part the placed step or Workflow gives (W-22).",
        "A check-passes condition reads a part that gives only check reports (W-22).",
        "A change-set-merged condition reads a part that gives only change sets (W-22).",
        "Only a choice condition names an expected choice.",
        "A choice condition names the option it expects.",
        "A choice condition reads the choice of a person step, or the export of a Workflow that "
        "holds one (W-22, ADR-0043 D7).",
    }
    unknown_type = "<https://dmw.example.org/items/wf-c/v1/outcome/6>"
    assert [finding.message for finding in result.findings if finding.focus == unknown_type] == []


@pytest.mark.asyncio
async def test_punning_agreement_allows_entailed_super_items_via_subclass(
    settings: DmwSettings,
) -> None:
    """Council C5: when item B specialises item A (rdfs:subClassOf), OWL 2 RL entails
    rdf:type A on B's version; VersionPunningAgreement accepts that and passes."""
    graph = b"""
@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix ex: <https://dmw.example.org/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix schema: <https://schema.org/> .
ex:anna a dmwp:Project .
ex:item-a a dmwp:Item , owl:Class ; rdfs:subClassOf dmwp:Prompt ;
    dmwp:inModule ex:anna ; dmwp:lifecycle dmwp:Active .
ex:item-a-v1 a dmwp:Prompt , ex:item-a ; dmwp:versionOf ex:item-a ;
    schema:name "General prompt" ; dmwp:contentDigest "sha256-jcs:aa" .
ex:item-b a dmwp:Item , owl:Class ; rdfs:subClassOf dmwp:Prompt , ex:item-a ;
    dmwp:inModule ex:anna ; dmwp:lifecycle dmwp:Active .
ex:item-b-v1 a dmwp:Prompt , ex:item-b ; dmwp:versionOf ex:item-b ;
    schema:name "Specific prompt" ; dmwp:contentDigest "sha256-jcs:bb" .
"""
    result = await _cardinalities(settings, graph)
    assert result.status is CheckStatus.PASSED, [finding.message for finding in result.findings]


async def _cardinalities(settings: DmwSettings, graph: bytes) -> CheckResult:
    """The cardinality shapes on `graph` alone, with the process ontology."""
    shapes = RdfGraphSource(name="cardinalities", turtle=CARDINALITIES.read_bytes())
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle),),
                data=(RdfGraphSource(name="graph", turtle=graph),),
                shapes_checks=(ShapesCheck("cardinalities", shapes, InferenceMode.OWL_2_RL),),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    return result


def _new_version(content: ProcessContent) -> ProcessItemVersion:
    return ProcessItemVersion(
        reference=VersionRef(item_id=ItemId.generate(), version=GitObjectId("7" * 40)),
        content=content,
    )


def _older_prompt_pin() -> ProcessItemVersion:
    """An agent step that pins an older version of its prompt, which no content version here
    holds: the writer names it with `dmwp:versionOf` only."""
    agent = next(
        version
        for version in seed_versions()
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, AgentStepDefinition)
    )
    assert isinstance(agent.content, StepContent)
    assert isinstance(agent.content.definition, AgentStepDefinition)
    prompt = VersionRef.parse(agent.content.definition.prompt)
    older = VersionRef(item_id=prompt.item_id, version=GitObjectId("5" * 40))
    definition = agent.content.definition.model_copy(update={"prompt": str(older)})
    return _new_version(agent.content.model_copy(update={"definition": definition}))


def _two_item_binding() -> ProcessItemVersion:
    """A tool step whose term selector reads two ontology modules, one floating and one
    pinned, so its binding names two items."""
    step = next(
        version
        for version in seed_versions()
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, ToolStepDefinition)
        and any(
            isinstance(source, SelectorSource)
            and isinstance(source.selector, OntologyTermsSelector)
            for source in version.content.definition.inputs.values()
        )
    )
    assert isinstance(step.content, StepContent)
    assert isinstance(step.content.definition, ToolStepDefinition)
    pinned = VersionRef(item_id=ItemId.generate(), version=GitObjectId("6" * 40))
    modules = (
        FloatingItemSelector(item=str(ItemId.generate())),
        PinnedItemSelector(version=str(pinned)),
    )
    inputs = {
        name: (
            source.model_copy(
                update={"selector": source.selector.model_copy(update={"modules": modules})}
            )
            if isinstance(source, SelectorSource)
            and isinstance(source.selector, OntologyTermsSelector)
            else source
        )
        for name, source in step.content.definition.inputs.items()
    }
    definition = step.content.definition.model_copy(update={"inputs": inputs})
    return _new_version(step.content.model_copy(update={"definition": definition}))
