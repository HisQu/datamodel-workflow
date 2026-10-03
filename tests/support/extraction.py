"""Synthetic draft contract checks; no ontology or historical approval implied."""

from __future__ import annotations

import json
from dataclasses import asdict


from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)

PROMPT = """schema_version: 2
id: extract_v1
stages:
  - id: extract
    parser: extract
    validator: extract
    feedback:
      - role: user
        template: 'Correct this extraction under the frozen contract: {issues}'
    messages:
      - role: system
        template: 'Extract asserted ABox triples from {sources}. Frozen model: {datamodel.relevant}. Constraints: {frozen_constraints}. Return {proposal_schema}. Intent: {intent}'
"""
SOURCE = PromptSource(
    repository="HisQu/test",
    commit_sha="a" * 40,
    path="prompts/extract.yaml",
    scope="default",
)


def rdf_input(path: str, content: bytes) -> RdfInput:
    return RdfInput(path, content, digest(content))


def provenance_schema_input() -> RdfInput:
    """Synthetic declarations for the actual fixed serializer contract, never policy approval."""
    from datamodel_workflow.provenance.recorded_events import PROVENANCE_TERM_ROLES

    from rdflib.namespace import OWL, RDF, RDFS

    content = "\n".join(
        f"<{iri}> a <{RDFS.Datatype if role.startswith('xsd:') else OWL.Class if role.split(':')[1][0].isupper() else RDF.Property}> ."
        for role, iri in sorted(PROVENANCE_TERM_ROLES.items())
    ).encode("utf-8")
    return rdf_input("provenance-fixture.ttl", content)


def extraction_contract(
    *,
    expected: ExpectedAnswer | None = None,
    declare_meta_class: bool = False,
    reviewed: bool = False,
) -> ValidationInput:
    ontology = (
        b"<https://example.test/Person> a <http://www.w3.org/2002/07/owl#Class> .\n"
        b"<http://www.w3.org/2000/01/rdf-schema#label> "
        b"a <http://www.w3.org/1999/02/22-rdf-syntax-ns#Property> .\n"
        b"<http://www.w3.org/2002/07/owl#sameAs> "
        b"a <http://www.w3.org/2002/07/owl#ObjectProperty> .\n"
    )
    if declare_meta_class:
        ontology += b"<http://www.w3.org/2002/07/owl#Class> a <http://www.w3.org/2002/07/owl#Class> .\n"
    tbox = rdf_input("core.ttl", ontology)
    shapes = rdf_input(
        "shapes.ttl",
        b"<https://example.test/PersonShape> a <http://www.w3.org/ns/shacl#NodeShape> .",
    )
    cq = CompetencyQuestion(
        "people",
        "Is there a person?",
        "fixture",
        "review:1",
        "core",
        "document",
        "ASK { ?s a <https://example.test/Person> }",
        expected=expected,
        reviewed_revision="review:1" if reviewed else None,
    )
    cq_bytes = json.dumps(
        {
            "schema_version": 1,
            "module_id": "core",
            "cqs": [asdict(cq)],
        }
    ).encode("utf-8")
    catalogue = ContentInput("cqs.json", cq_bytes, digest(cq_bytes))
    module = {
        "module_id": "core",
        "ontology_iri": "https://example.test/core",
        "declaration_present": True,
        "tbox": {
            "repository": "HisQu/test",
            "commit_sha": "a" * 40,
            "path": tbox.path,
            "sha256": tbox.sha256,
            "blob_sha": git_blob_sha(tbox.content),
        },
        "artifacts": [
            {
                "role": role,
                "source": {
                    "repository": "HisQu/test",
                    "commit_sha": "a" * 40,
                    "path": item.path,
                    "sha256": item.sha256,
                    "blob_sha": git_blob_sha(item.content),
                },
            }
            for role, item in (("shapes", shapes), ("cqs", catalogue))
        ],
    }
    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["core"],
                "modules": [module],
                "import_edges": [],
            }
        )
    )
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(tbox,),
        abox=rdf_input("draft-abox.nt", b""),
        shapes=shapes,
        cqs=(cq,),
        cq_catalogues={"core": catalogue},
        policy=ValidationPolicy(require_shapes=True),
        manifest_json=manifest.model_dump_json().encode("utf-8"),
        unconstrained_terms={"https://example.test/Person": "fixture only"},
    )


def extraction_source() -> SourceDocument:
    text = "Alice is a person."
    document = document_reference(
        project_id="test",
        corpus_id="records",
        document_id="record-1",
        revision="1",
        text=text,
    )
    return SourceDocument(
        source_id="record-1",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document,
                segment_id="whole",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )
