"""Offline contract checks for external schema discovery."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import hashlib
from pathlib import Path

import pytest

from rdflib import Graph

from datamodel_workflow.datamodel.snapshots.ports import HttpRdfResponse
from datamodel_workflow.datamodel.snapshots.errors import LinkedDataRetrievalError
from datamodel_workflow.datamodel.snapshots.ports import LinkedDataPolicy
from datamodel_workflow.datamodel.snapshots.linked_data import (
    canonicalize_linked_document,
    discover_linked_data,
)
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog


ROOT = """@prefix ex: <https://example.org/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<https://example.org/core> a owl:Ontology ; owl:imports <https://example.org/external> .
ex:Book a owl:Class ; rdfs:subClassOf <https://example.org/vocab#Work> .
<https://example.org/vocab#Work> rdfs:isDefinedBy <https://example.org/vocab.ttl> .
"""


def _reader(documents: dict[str, bytes], calls: list[str]):
    def read(url: str, _policy: LinkedDataPolicy) -> HttpRdfResponse:
        calls.append(url)
        if url not in documents:
            raise LinkedDataRetrievalError("fixture unavailable")
        return HttpRdfResponse(url, url, "text/turtle", "turtle", documents[url])

    return read


def test_exact_import_and_term_definition_are_separate_read_only_documents() -> None:
    calls: list[str] = []
    documents = {
        "https://example.org/external": b"<https://example.org/external> a <http://www.w3.org/2002/07/owl#Ontology> .",
        "https://example.org/vocab.ttl": b"<https://example.org/vocab#Work> a <http://www.w3.org/2000/01/rdf-schema#Class> .",
    }
    result = discover_linked_data(
        Graph().parse(data=ROOT, format="turtle"),
        owned_ontology_iris={"https://example.org/core"},
        import_map={},
        policy=LinkedDataPolicy(enabled=True),
        reader=_reader(documents, calls),
        bounded_executor=run_bounded,
    )
    assert calls == ["https://example.org/external", "https://example.org/vocab.ttl"]
    assert [(item.kind, item.iri, item.status) for item in result.resolutions] == [
        ("import", "https://example.org/external", "resolved"),
        ("term", "https://example.org/vocab#Work", "resolved"),
    ]
    assert len(result.documents) == 2
    for doc in result.documents:
        assert doc.raw_sha256 == hashlib.sha256(doc.raw).hexdigest()
        assert doc.canonical_sha256 == hashlib.sha256(doc.canonical_turtle).hexdigest()
        assert len(Graph().parse(data=doc.canonical_turtle, format="turtle")) == 1


def test_retrieved_rdf_without_exact_declaration_does_not_resolve_term() -> None:
    graph = Graph().parse(data=ROOT, format="turtle")
    docs = {
        "https://example.org/external": b"<https://example.org/external> a <http://www.w3.org/2002/07/owl#Ontology> .",
        "https://example.org/vocab.ttl": b"<https://example.org/vocab#Other> a <http://www.w3.org/2000/01/rdf-schema#Class> .",
    }
    result = discover_linked_data(
        graph,
        owned_ontology_iris={"https://example.org/core"},
        import_map={},
        policy=LinkedDataPolicy(enabled=True),
        reader=_reader(docs, []),
        bounded_executor=run_bounded,
    )
    term = next(item for item in result.resolutions if item.kind == "term")
    assert term.status == "retrieval_failed"  # The fallback document is unavailable.
    assert term.document_sha256 is None


def test_configured_document_source_retains_requested_term_and_requires_its_declaration() -> (
    None
):
    root = Graph().parse(
        data="""@prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        <https://example.org/core> a owl:Ontology .
        <https://example.org/core#Item> a owl:Class ;
            rdfs:subClassOf <http://example.org/vocab#Term> .
    """,
        format="turtle",
    )
    source = "https://raw.example.org/pinned/schema.rdf"
    policy = LinkedDataPolicy(
        enabled=True, document_sources=(("http://example.org/vocab", source),)
    )
    calls: list[str] = []
    resolved = discover_linked_data(
        root,
        owned_ontology_iris={"https://example.org/core"},
        import_map={},
        policy=policy,
        reader=_reader(
            {
                source: b"<http://example.org/vocab#Term> a <http://www.w3.org/2000/01/rdf-schema#Class> ."
            },
            calls,
        ),
        bounded_executor=run_bounded,
    )
    assert calls == [source]
    assert resolved.documents[0].requested_url == source
    assert [(item.iri, item.status) for item in resolved.resolutions] == [
        ("http://example.org/vocab#Term", "resolved")
    ]

    missing = discover_linked_data(
        root,
        owned_ontology_iris={"https://example.org/core"},
        import_map={},
        policy=policy,
        reader=_reader(
            {
                source: b"<http://example.org/vocab#Other> a <http://www.w3.org/2000/01/rdf-schema#Class> ."
            },
            [],
        ),
        bounded_executor=run_bounded,
    )
    assert missing.resolutions[0].status != "resolved"


def test_document_source_config_is_sorted_immutable_and_records_nonempty_mapping() -> (
    None
):
    config = SnapshotCatalog.model_validate(
        {
            "root_module_ids": ["core"],
            "modules": [
                {
                    "module_id": "core",
                    "ontology_iri": "https://example.org/core",
                    "tbox": {
                        "repository": "owner/repo",
                        "ref_type": "commit",
                        "ref_name": "a" * 40,
                        "path": "core.ttl",
                    },
                }
            ],
            "linked_data": {
                "enabled": True,
                "document_sources": {
                    "https://example.org/z": "https://raw.example.org/z.rdf",
                    "https://example.org/a": "https://raw.example.org/a.rdf",
                },
            },
        }
    )
    assert config.linked_data.document_sources == (
        ("https://example.org/a", "https://raw.example.org/a.rdf"),
        ("https://example.org/z", "https://raw.example.org/z.rdf"),
    )
    assert config.model_dump(mode="json")["linked_data"]["document_sources"] == {
        "https://example.org/a": "https://raw.example.org/a.rdf",
        "https://example.org/z": "https://raw.example.org/z.rdf",
    }
    assert "document_sources" not in LinkedDataPolicy(enabled=True).recorded_policy()
    previous = config.linked_data
    with pytest.raises(ValueError):
        LinkedDataPolicy(
            document_sources=(("https://example.org/a", "http://127.0.0.1/private#x"),)
        )
    assert config.linked_data is previous
    assert LinkedDataPolicy(
        document_sources=(("https://example.org/a", "http://127.0.0.1/private"),)
    ).document_sources == (("https://example.org/a", "http://127.0.0.1/private"),)


def test_import_map_to_owned_module_requires_no_http_fetch() -> None:
    graph = Graph().parse(data=ROOT, format="turtle")
    calls: list[str] = []
    result = discover_linked_data(
        graph,
        owned_ontology_iris={
            "https://example.org/core",
            "https://example.org/canonical",
        },
        import_map={"https://example.org/external": "https://example.org/canonical"},
        policy=LinkedDataPolicy(enabled=True),
        reader=_reader({}, calls),
        bounded_executor=run_bounded,
    )
    assert "https://example.org/external" not in calls
    assert not any(item.kind == "import" for item in result.resolutions)


def test_byte_limit_fails_as_retrieval_diagnostic() -> None:
    graph = Graph().parse(data=ROOT, format="turtle")
    result = discover_linked_data(
        graph,
        owned_ontology_iris={"https://example.org/core"},
        import_map={},
        policy=LinkedDataPolicy(enabled=True, max_document_bytes=10),
        reader=_reader({"https://example.org/external": b"x" * 11}, []),
        bounded_executor=run_bounded,
    )
    assert (
        next(item for item in result.resolutions if item.kind == "import").status
        == "retrieval_failed"
    )


def test_same_raw_relative_rdf_at_two_base_urls_has_distinct_canonical_identity() -> (
    None
):
    root = Graph().parse(
        data="""@prefix owl: <http://www.w3.org/2002/07/owl#> .
        <https://example.org/core> a owl:Ontology ; owl:imports
        <https://example.org/one>, <https://example.org/two> .""",
        format="turtle",
    )
    raw = b"<> a <http://www.w3.org/2002/07/owl#Ontology> ."
    result = discover_linked_data(
        root,
        owned_ontology_iris={"https://example.org/core"},
        import_map={},
        policy=LinkedDataPolicy(enabled=True),
        reader=_reader(
            {"https://example.org/one": raw, "https://example.org/two": raw}, []
        ),
        bounded_executor=run_bounded,
    )
    assert len(result.documents) == 2
    assert len({doc.raw_sha256 for doc in result.documents}) == 1
    assert len({doc.canonical_sha256 for doc in result.documents}) == 2
    assert all(item.status == "resolved" for item in result.resolutions)


def test_jsonld_remote_context_rejected_before_parse(monkeypatch) -> None:
    response = HttpRdfResponse(
        "https://example.org/x",
        "https://example.org/x",
        "application/ld+json",
        "json-ld",
        b'{"@context":"file:///private/context.json","@id":"https://example.org/x"}',
    )
    # Execute the parser at its local boundary so a forbidden context must fail
    # before RDFLib can read the referenced file. Process isolation is tested separately.
    import datamodel_workflow.datamodel.snapshots.linked_data as linked_data

    graph_parser = linked_data.Graph.parse
    monkeypatch.setattr(
        linked_data.Graph,
        "parse",
        lambda *_args, **_kwargs: pytest.fail("RDF parser read a remote context"),
    )
    before = response.raw
    with pytest.raises(LinkedDataRetrievalError) as rejected:
        canonicalize_linked_document(
            response,
            LinkedDataPolicy(enabled=True),
            bounded_executor=lambda function, args, **_kwargs: function(*args),
        )
    assert isinstance(rejected.value.__cause__, ValueError)
    assert response.raw == before
    monkeypatch.setattr(linked_data.Graph, "parse", graph_parser)
    local_context = HttpRdfResponse(
        response.requested_url,
        response.final_url,
        response.media_type,
        response.rdf_format,
        b'{"@context":{},"@id":"https://example.org/x","@type":"http://www.w3.org/2002/07/owl#Ontology"}',
    )
    accepted = canonicalize_linked_document(
        local_context,
        LinkedDataPolicy(enabled=True),
        bounded_executor=lambda function, args, **_kwargs: function(*args),
    )
    assert accepted.ontology_iris == ("https://example.org/x",)
    assert accepted.raw == local_context.raw


def test_rdfxml_external_file_entity_cannot_supply_triples(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("FILE_ENTITY_MARKER", encoding="utf-8")
    raw = f'''<!DOCTYPE rdf:RDF [<!ENTITY secret SYSTEM "{secret.as_uri()}">]>
      <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
               xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#">
        <rdf:Description rdf:about="https://example.org/x">
          <rdfs:label>&secret;</rdfs:label>
        </rdf:Description>
      </rdf:RDF>'''.encode()
    response = HttpRdfResponse(
        "https://example.org/x",
        "https://example.org/x",
        "application/rdf+xml",
        "xml",
        raw,
    )
    try:
        document = canonicalize_linked_document(
            response, LinkedDataPolicy(enabled=True), bounded_executor=run_bounded
        )
    except LinkedDataRetrievalError:
        return  # Rejecting the entity is also safe.
    assert b"FILE_ENTITY_MARKER" not in document.canonical_turtle
