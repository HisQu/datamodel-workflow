"""Pure request tools never expand a prepared run's authority or source set."""

from __future__ import annotations

from dataclasses import replace

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS

from src.datamodel_workflow.generation.examples import Example
from src.datamodel_workflow.generation.request_tools import (
    RequestToolContext, ToolContextError, ToolInputError, execute_request_tool,
    tool_definitions,
)
from src.datamodel_workflow.generation.stages.modelling import SourceDocument
from src.datamodel_workflow.knowledge import KnowledgeConfig, build_index
from src.datamodel_workflow.text_references import document_reference, segment_reference
from src.datamodel_workflow.validation.models import CompetencyQuestion

EX = Namespace("https://example.test/model#")
SNAPSHOT = "a" * 64
TOOLS = (
    "term_details", "term_neighbors", "term_search", "term_contracts",
    "similar_examples", "source_reference",
)


def context() -> RequestToolContext:
    graph = Graph()
    graph.add((EX.Petition, RDF.type, OWL.Class))
    graph.add((EX.Petition, RDFS.label, Literal("Petition")))
    graph.add((EX.Petition, RDFS.comment, Literal("A request in a source")))
    graph.add((EX.Petition, RDFS.subClassOf, EX.Document))
    graph.add((EX.Document, RDF.type, OWL.Class))
    graph.add((EX.Document, RDFS.label, Literal("Document")))
    config = KnowledgeConfig.model_validate({
        "modules": [{"module_id": "core", "ontology_iri": str(EX),
                     "repository": "owner/model", "path": "core.ttl",
                     "owned_namespaces": [str(EX)]}],
        "definition_predicates": [str(RDFS.comment)],
    })
    index = build_index({"core": graph}, config=config, closure_sha256=SNAPSHOT)
    text = "Petitioner asks for a favor."
    document = document_reference(
        project_id="rg", corpus_id="rg", document_id="10100014",
        revision="v1", text=text,
    )
    source = SourceDocument(
        source_id="s1", document=document, text=text,
        segments=(segment_reference(
            document=document, segment_id="header", text=text,
            start=0, end=len(text),
        ),),
    )
    example = Example(
        document=document, source_text=text, accepted_output={"type": "Petition"},
        snapshot_sha256=SNAPSHOT, score=0.9, explanation="Reviewed interpretation",
    )
    cq = CompetencyQuestion(
        cq_id="cq1", question="Who petitioned?", origin="review",
        revision="v1", module_id="core", scope="document",
    )
    return RequestToolContext(
        project_id="rg", branch="main", snapshot_sha256=SNAPSHOT,
        index=index, enabled_tools=TOOLS, sources=(source,), examples=(example,),
        cqs_by_term={str(EX.Petition): (cq,)},
        shapes_by_term={str(EX.Petition): ("Petition has a petitioner",)},
        resolved_references={"@1/14": "s1"},
    )


def test_stage_allowlist_and_stable_bounded_term_results() -> None:
    prepared = context()
    assert [definition.name for definition in tool_definitions(("term_details",))] == ["term_details"]
    details = execute_request_tool("term_details", {"iri": str(EX.Petition)}, prepared)
    assert details["label"] == "Petition"
    assert details["relations"][0]["target_iri"] == str(EX.Document)
    assert details == execute_request_tool("term_details", {"iri": str(EX.Petition)}, prepared)
    assert execute_request_tool("term_search", {"query": "petition", "limit": 1}, prepared)["terms"][0]["iri"] == str(EX.Petition)
    assert execute_request_tool("term_neighbors", {"iri": str(EX.Petition)}, prepared)["neighbors"]
    contracts = execute_request_tool("term_contracts", {"iri": str(EX.Petition)}, prepared)
    assert contracts["cqs"][0]["reviewed"] is False
    assert contracts["shapes"][0]["text"] == "Petition has a petitioner"
    with pytest.raises(ToolInputError, match="unavailable"):
        execute_request_tool("term_search", {"query": "petition"}, replace(prepared, enabled_tools=("term_details",)))


def test_only_prepared_sources_and_accepted_examples_are_visible() -> None:
    prepared = context()
    found = execute_request_tool("source_reference", {"reference": "@1/14"}, prepared)
    assert found["document"]["document_id"] == "10100014"
    assert found["text"]["text"] == prepared.sources[0].text
    assert execute_request_tool("similar_examples", {}, prepared)["examples"][0]["accepted_output"]["text"] == '{"type": "Petition"}'
    for reference in ("@1/15", "10100015", "../secrets"):
        with pytest.raises(ToolInputError, match="prepared authorized"):
            execute_request_tool("source_reference", {"reference": reference}, prepared)
    with pytest.raises(ToolContextError, match="snapshot"):
        replace(prepared, snapshot_sha256="b" * 64)
    with pytest.raises(ToolContextError, match="project scope"):
        foreign = prepared.sources[0].model_copy(update={
            "document": prepared.sources[0].document.model_copy(update={"project_id": "other"}),
        })
        replace(prepared, sources=(foreign,))


def test_invalid_arguments_and_truncation_are_explicit() -> None:
    prepared = context()
    for arguments in ({"query": "Petition", "project_id": "other"},
                      {"query": "Petition", "limit": True},
                      {"query": "Petition", "limit": 11}):
        with pytest.raises(ToolInputError):
            execute_request_tool("term_search", arguments, prepared)
    with pytest.raises(ToolInputError):
        execute_request_tool("term_details", {"iri": str(EX.Unknown)}, prepared)
    with pytest.raises(ToolContextError):
        tool_definitions(("not_installed",))
    long_text = "A" * 7000
    revised = document_reference(
        project_id="rg", corpus_id="rg", document_id="10100014",
        revision="v2", text=long_text,
    )
    large = SourceDocument(
        source_id="s1", document=revised, text=long_text,
        segments=(segment_reference(
            document=revised, segment_id="body", text=long_text,
            start=0, end=len(long_text),
        ),),
    )
    result = execute_request_tool(
        "source_reference", {"reference": "s1"}, replace(prepared, sources=(large,)),
    )
    assert result["text"] == {"text": "A" * 6000, "truncated": True, "total_characters": 7000}
