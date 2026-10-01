"""The executable Core catalogue pins the reproduced dependency and its evidence."""

import hashlib
import json
from pathlib import Path

from rdflib import Graph, OWL, RDF, URIRef

from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import git_blob_sha

ROOT = Path(__file__).resolve().parents[2]


def test_hico_conversion_matches_pinned_catalog_and_provenance():
    catalog = SnapshotCatalog.model_validate_json(
        (ROOT / "tests/fixtures/knowledge/core-catalog.json").read_text(
            encoding="utf-8"
        )
    )
    assert set(catalog.root_module_ids) == {
        "fco",
        "fco_extraction",
        "rgo_core",
        "rgo_bibliography",
        "rgo_events",
        "rgo_geo",
    }
    assert all(
        module.tbox.ref_type == "commit" and module.tbox.ref_name != "0" * 40
        for module in catalog.modules
    )
    hico = next(module for module in catalog.modules if module.module_id == "hico")
    provenance = next(
        artifact.source
        for artifact in hico.artifacts
        if artifact.role == "build_provenance"
    )
    assert (hico.tbox.repository, hico.tbox.ref_name) == (
        provenance.repository,
        provenance.ref_name,
    )
    evidence = json.loads((ROOT / provenance.path).read_text(encoding="utf-8"))
    content = (ROOT / hico.tbox.path).read_bytes()
    assert hico.tbox.path == evidence["output"]["path"]
    assert len(content) == evidence["output"]["bytes"]
    assert hashlib.sha256(content).hexdigest() == evidence["output"]["sha256"]
    assert git_blob_sha(content) == evidence["output"]["git_blob_sha1"]
    graph = Graph().parse(data=content, format="turtle")
    assert len(graph) == evidence["output"]["triples"]
    assert set(graph.subjects(RDF.type, OWL.Ontology)) == {URIRef(hico.ontology_iri)}
    assert not list(graph.triples((None, OWL.imports, None)))
