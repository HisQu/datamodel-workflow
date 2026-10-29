"""The library's exporter cardinality shapes (`dmw-process-cardinalities.ttl`): they hold on
what the real process graph writer builds, and each bites on its broken case (AR-02)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_values import FloatingItemSelector, PinnedItemSelector
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_VOCABULARY_VERSION
from dmw.content.process.selectors import OntologyTermsSelector
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckRequest,
    CheckStatus,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.process.graph.process_graph_inputs import checked, seed_versions

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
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
async def test_each_cardinality_shape_bites_on_its_broken_case(settings: DmwSettings) -> None:
    shapes = RdfGraphSource(name="cardinalities", turtle=CARDINALITIES.read_bytes())
    broken = (Path(__file__).parent / "cardinality_violations.ttl").read_bytes()
    engine = build_check_engine(settings.data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(RdfGraphSource(name=PROCESS_VOCABULARY_VERSION, turtle=DMWP.turtle),),
                data=(RdfGraphSource(name="broken", turtle=broken),),
                shapes_checks=(ShapesCheck("cardinalities", shapes, InferenceMode.OWL_2_RL),),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    assert {finding.message for finding in result.findings} == {
        "An item the graph describes has its lifecycle state.",
        "A value type the process ontology or XML Schema names is a data type (a class under "
        "dmwp:Data) or a literal type the ontology lists (V2).",
        "schema:valueRequired and schema:defaultValue belong to inputs only.",
        "A workflow step places exactly one step definition or Workflow version.",
        "Among the item versions the graph describes, a Workflow version is derived only from "
        "Workflow versions.",
        "A deprecated, retired or withdrawn item is mirrored as owl:deprecated true.",
        "A project's bindings fill each role with exactly one item.",
        "A tool parameter's contract names its type: yes or no, a whole number, a number or text.",
        "A workflow step placing a step definition has a start mode; one placing a Workflow has "
        "none (V22).",
        "A tool step runs one tool: an item tool or a built-in tool.",
        "A tool step that proposes a corpus import says how it is applied (D-7).",
        "A person step asks for one kind of response (W-11).",
        "An artifact the graph describes names its media type.",
    }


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
