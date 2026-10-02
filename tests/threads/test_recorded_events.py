"""All recorded event families share one factual, text-free PROV mapping."""

from datetime import UTC, datetime

import pytest
from rdflib import Graph
from rdflib.namespace import PROV, RDF

from datamodel_workflow.provenance.recorded_events import (
    EVENT_ROLES,
    RecordedEvent,
    emit_recorded_event,
    entity,
    person,
)
from datamodel_workflow.rdf.graphs import canonical_rdf_input


@pytest.mark.parametrize("kind", tuple(EVENT_ROLES))
def test_recorded_event_families_use_the_same_mapping_without_private_bodies(kind):
    graph = Graph()
    output = entity(graph, "project", "receipt", ("record", "a" * 64))
    source = entity(graph, "project", "source", ("document", "b" * 64))
    actor = person(graph, "project", "recorded-editor")
    event = RecordedEvent(
        kind=kind,
        project_id="project",
        identity=("record",),
        output=output,
        inputs=(source,),
        actor=actor,
        created_at=datetime(2026, 9, 30, tzinfo=UTC),
    )
    action = emit_recorded_event(graph, event)
    assert (output, PROV.wasGeneratedBy, action) in graph
    assert (action, PROV.used, source) in graph
    assert (action, PROV.wasAssociatedWith, actor) in graph
    assert graph.value(output, PROV.generatedAtTime).toPython() == event.created_at
    first = canonical_rdf_input("provenance.nt", graph, format="nt")
    emit_recorded_event(graph, event)
    assert canonical_rdf_input("provenance.nt", graph, format="nt") == first
    assert b"recorded-editor" not in first.content
    assert not list(graph.triples((None, RDF.type, PROV.Plan)))
    assert not list(graph.triples((None, PROV.startedAtTime, None)))
    assert not list(graph.triples((None, PROV.endedAtTime, None)))


def test_unknown_annotation_editor_and_unrecorded_time_stay_unknown():
    graph = Graph()
    output = entity(graph, "project", "draft", ("draft", 2, "a" * 64))
    action = emit_recorded_event(
        graph,
        RecordedEvent(
            kind="annotation_edit",
            project_id="project",
            identity=("draft", 2),
            output=output,
        ),
    )
    assert (output, PROV.wasGeneratedBy, action) in graph
    assert not list(graph.triples((action, PROV.wasAssociatedWith, None)))
    assert not list(graph.triples((output, PROV.generatedAtTime, None)))
    assert not list(graph.triples((output, PROV.wasRevisionOf, None)))
