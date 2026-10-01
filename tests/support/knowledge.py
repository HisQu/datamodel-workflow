"""Pure request tools never expand a prepared run's authority or source set."""

from __future__ import annotations


from rdflib import Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS

from datamodel_workflow.generation.examples import AcceptedExampleGroup, Example
from datamodel_workflow.generation.request_tools import (
    RequestToolContext,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.knowledge import KnowledgeConfig, build_index
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.validation.models import CompetencyQuestion

EX = Namespace("https://example.test/model#")
SNAPSHOT = "a" * 64
TOOLS = (
    "term_details",
    "term_neighbors",
    "term_search",
    "term_contracts",
    "similar_examples",
    "source_reference",
)


def request_tool_context() -> RequestToolContext:
    graph = Graph()
    graph.add((EX.Petition, RDF.type, OWL.Class))
    graph.add((EX.Petition, RDFS.label, Literal("Petition")))
    graph.add((EX.Petition, RDFS.comment, Literal("A request in a source")))
    graph.add((EX.Petition, RDFS.subClassOf, EX.Document))
    graph.add((EX.Document, RDF.type, OWL.Class))
    graph.add((EX.Document, RDFS.label, Literal("Document")))
    config = KnowledgeConfig.model_validate(
        {
            "modules": [
                {
                    "module_id": "core",
                    "ontology_iri": str(EX),
                    "repository": "owner/model",
                    "path": "core.ttl",
                    "owned_namespaces": [str(EX)],
                }
            ],
            "definition_predicates": [str(RDFS.comment)],
        }
    )
    index = build_index({"core": graph}, config=config, closure_sha256=SNAPSHOT)
    text = "Petitioner asks for a favor."
    document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="10100014",
        revision="v1",
        text=text,
    )
    source = SourceDocument(
        source_id="s1",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document,
                segment_id="header",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )
    example = Example(
        document=document,
        source_text=text,
        accepted_output={"type": "Petition"},
        snapshot_sha256=SNAPSHOT,
        score=0.9,
        explanation="Reviewed interpretation",
    )
    cq = CompetencyQuestion(
        cq_id="cq1",
        question="Who petitioned?",
        origin="review",
        revision="v1",
        module_id="core",
        scope="document",
    )
    return RequestToolContext(
        project_id="rg",
        branch="main",
        snapshot_sha256=SNAPSHOT,
        index=index,
        enabled_tools=TOOLS,
        sources=(source,),
        example_groups=(
            AcceptedExampleGroup(
                task="annotation",
                examples=(example,),
                selection_reason="selected",
            ),
        ),
        cqs_by_term={str(EX.Petition): (cq,)},
        shapes_by_term={str(EX.Petition): ("Petition has a petitioner",)},
        resolved_references={"@1/14": "s1"},
    )
