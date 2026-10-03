"""Audited imports completed before a worker accepts serialized task data."""

from __future__ import annotations

import importlib
import sys
from importlib.abc import MetaPathFinder
from importlib.machinery import ModuleSpec


class SandboxImportError(ImportError):
    """An offline tool attempted to load code outside its initialized closure."""


class _RejectUnloadedModules(MetaPathFinder):
    def find_spec(
        self, fullname: str, path: object = None, target: object = None
    ) -> ModuleSpec | None:
        raise SandboxImportError(f"Sandbox module was not preloaded: {fullname}")


def preload_offline_tools(extra_module: str | None = None) -> None:
    """Import code, never app/bootstrap/client construction or provider calls.

    ssl must retain the real socket class during its class definitions. Parser
    plugins and pySHACL's packaged shapes are deliberately warmed here, before
    network denial. No task bytes have been received yet.
    """
    for module in (
        "ssl",
        "xml.sax.expatreader",
        "rdflib.plugins.parsers.notation3",
        "rdflib.plugins.parsers.ntriples",
        "rdflib.plugins.parsers.rdfxml",
        "rdflib.plugins.parsers.jsonld",
        "rdflib.plugins.serializers.nt",
        "rdflib.plugins.serializers.turtle",
        "rdflib.plugins.serializers.nquads",
        "rdflib.plugins.stores.memory",
        "rdflib.plugins.sparql",
        "pyshacl",
        "pyshacl.errors",
        "datamodel_workflow.core.artifacts",
        "datamodel_workflow.core.context",
        "datamodel_workflow.core.errors",
        "datamodel_workflow.core.reports",
        "datamodel_workflow.core.scopes",
        "datamodel_workflow.core.source",
        "datamodel_workflow.rdf",
        "datamodel_workflow.knowledge.selection",
        "datamodel_workflow.datamodel.validation.rdf",
        "datamodel_workflow.datamodel.validation.shacl",
        "datamodel_workflow.datamodel.validation.cq",
        "datamodel_workflow.datamodel.validation.datasets",
        "datamodel_workflow.datamodel.design.candidate",
        "datamodel_workflow.datamodel.design.proposals",
        "datamodel_workflow.datamodel.design.review",
        "datamodel_workflow.datamodel.snapshots.linked_data",
        "datamodel_workflow.extraction.precheck",
        "datamodel_workflow.export.projection",
    ):
        importlib.import_module(module)
    if extra_module:
        importlib.import_module(extra_module)
    # Exercise plugin resolution, serializers, SPARQL and packaged meta-SHACL
    # loading without user input or any IRI retrieval.
    from rdflib import Graph
    from pyshacl import validate

    graph = Graph().parse(data="<urn:s> <urn:p> <urn:o> .", format="turtle")
    Graph().parse(data=graph.serialize(format="nt"), format="nt")
    Graph().parse(
        data='<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"/>',
        format="xml",
    )
    Graph().parse(data='{"@id":"urn:s"}', format="json-ld")
    graph.query("ASK { ?s ?p ?o }")
    validate(graph, shacl_graph=Graph(), meta_shacl=True, do_owl_imports=False)


def forbid_lazy_imports() -> None:
    sys.meta_path.insert(0, _RejectUnloadedModules())
