"""Spec: ADR-0043 D8 and acceptance 15 (built provisionally, awaiting acceptance). The process
graph states an abstract step as a `dmwp:AbstractStep` with what may fill it and no
definition, and a sub-workflow use's bindings as `dmwp:DefinitionBinding` nodes that
`dmwp:bindsDefinition` the version filling each; the declarations read back from the graph
equal the files, wires included, and the amended shapes accept it, PS-6 counting a pin made
only through a binding. Fictional items (the acceptance fixture of `abstract_step_fixtures`)."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.declaration_reader import (
    DeclarationReader,
    PlacedAbstractStep,
    PlacedBinding,
    PlacedStep,
)
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph_quads
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    AbstractStepUse,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.process.abstract_step_fixtures import Fixture
from tests.content.process.graph.process_shape_cases import (
    IRIS,
    findings_of,
    graph_of,
    new_version,
    report_on,
)
from tests.content.process.item_checks import support

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.workflows import InputBinding, WorkflowStep
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.instance_iris import InstanceIris


def _wires(bindings: Mapping[str, InputBinding] | None) -> dict[str, tuple[str, str]]:
    """What the graph keeps of a placement's wires: a fork point's link names no step."""
    return {
        name: (binding.from_step, binding.part)
        for name, binding in (bindings or {}).items()
        if binding.from_step != FORK_POINT_STEP
    }


def placed_as_declared(use: WorkflowStep, iris: InstanceIris) -> PlacedStep | PlacedAbstractStep:
    """A placement as the declaration reader should read it back from the graph."""
    match use:
        case StepUse():
            return PlacedStep(
                key=use.key,
                definition=iris.item_version(VersionRef.parse(use.step)),
                role=use.role,
                start=use.start,
                wires=_wires(use.input_bindings),
            )
        case SubWorkflowUse():
            return PlacedStep(
                key=use.key,
                definition=iris.item_version(VersionRef.parse(use.workflow)),
                role=use.role,
                start=None,
                wires=_wires(use.input_bindings),
                bindings=tuple(
                    PlacedBinding(
                        key=key,
                        definition=iris.item_version(VersionRef.parse(binding.definition)),
                        wires=_wires(binding.input_bindings),
                    )
                    for key, binding in sorted((use.definitions or {}).items())
                ),
            )
        case AbstractStepUse():
            return PlacedAbstractStep(
                key=use.key,
                accepts=tuple(sorted(use.accepts)),
                required=use.required,
                role=use.role,
                start=use.start,
                label=use.label,
                description=use.description,
                wires=_wires(use.input_bindings),
            )


def _versions(items: Fixture) -> list[ProcessItemVersion]:
    return [
        ProcessItemVersion(reference=reference, content=content)
        for reference, (_kind, content) in items.repository.items.items()
        if content is not None
    ]


def _reader(
    versions: list[ProcessItemVersion],
) -> tuple[DeclarationReader, set[tuple[str, str, str]]]:
    quads = tuple(
        process_graph_quads(
            ProcessGraphInput(
                content_version=CollectionVersionRef(
                    CollectionId.generate(), GitObjectId("b" * 40)
                ),
                project_id=ProjectId.generate(),
                versions=tuple(versions),
                types=core_types(),
            ),
            IRIS,
        )
    )
    statements = {
        (q.subject.value, q.predicate.value, q.object.value)
        for q in quads
        if isinstance(q.object, Iri)
    }
    return DeclarationReader(quads), statements


def test_the_graph_states_abstract_steps_and_bindings_and_reads_them_back() -> None:
    items = Fixture()
    reader, statements = _reader(_versions(items))

    for reference in (items.skeleton, items.annotation_mode, items.modelling_mode):
        content = items.repository.read(reference)
        assert isinstance(content, WorkflowContent)
        assert reader.workflow_steps(IRIS.item_version(reference)) == tuple(
            placed_as_declared(use, IRIS) for use in content.steps
        )
    produce = IRIS.item_version(items.skeleton).child("steps", "produce").value
    binding = (
        IRIS.item_version(items.annotation_mode)
        .child("steps", "develop", "definitions", "produce")
        .value
    )
    rdf_type = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    assert (produce, rdf_type, DMWP.term("AbstractStep").value) in statements
    assert not any(
        s == produce and p == DMWP.term("usesDefinition").value for s, p, _ in statements
    )
    assert (binding, rdf_type, DMWP.term("DefinitionBinding").value) in statements
    assert (
        binding,
        DMWP.term("bindsDefinition").value,
        IRIS.item_version(items.annotate).value,
    ) in statements
    assert (binding, DMWP.term("bindsAbstractStep").value, produce) in statements


def test_a_definition_bindings_own_wires_read_back() -> None:
    items = Fixture()
    wired = items.add(
        180,
        support.workflow(
            [
                {
                    "key": "ask",
                    "step": str(items.intent),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                },
                {
                    "key": "develop",
                    "workflow": str(items.skeleton),
                    "role": "main",
                    "definitions": {
                        "produce": {
                            "definition": str(items.draft),
                            "input_bindings": {"intent": {"from_step": "ask", "part": "comment"}},
                        },
                        "check": {"definition": str(items.check)},
                        "review": {"definition": str(items.review)},
                    },
                },
            ]
        ),
    )
    reader, _ = _reader(_versions(items))

    (_ask, develop) = reader.workflow_steps(IRIS.item_version(wired))
    assert isinstance(develop, PlacedStep)
    assert {binding.key: dict(binding.wires) for binding in develop.bindings}["produce"] == {
        "intent": ("ask", "comment")
    }
    assert MappingProxyType(dict(develop.wires)) == {}


@pytest.mark.asyncio
async def test_the_amended_shapes_accept_abstract_steps_and_ps6_follows_bindings(
    settings: DmwSettings,
) -> None:
    items = Fixture()
    versions = _versions(items)
    orphan = new_version(support.step(support.tool_step(name="Unused fictional step")))
    report = await report_on(settings, graph_of([*versions, orphan]), versions)

    annotate = next(version for version in versions if version.reference == items.annotate)
    draft = next(version for version in versions if version.reference == items.draft)
    assert findings_of(report, "PS-6", annotate) == []
    assert findings_of(report, "PS-6", draft) == []  # pinned only through bindings
    assert findings_of(report, "PS-6", orphan) == ["warning"]
    shape_messages = [
        finding.message
        for result in report.results
        for finding in result.findings
        if "workflow step places" in finding.message or "definition binding" in finding.message
    ]
    assert shape_messages == []
