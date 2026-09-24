"""Synthetic modelling proposal and pinned closure fixtures shared across test modules."""

from __future__ import annotations

import json

from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.datamodel_snapshots.models import SnapshotManifest
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.generation.prompts import PromptSource
from src.datamodel_workflow.generation.modelling import ModellingInput
from src.datamodel_workflow.generation.stages.modelling import SourceDocument
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.text_references import document_reference, segment_reference
from src.datamodel_workflow.validation import (
    CompetencyQuestion,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    ValidationInput,
    ValidationPolicy,
)

EX = "https://example.org/own#"
TBOX = f"""@prefix own: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
own:Petition a owl:Class .
"""
IMPORTED_TBOX = """@prefix ext: <https://external.test/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ext:Person a owl:Class .
"""
ABOX = f"""@prefix own: <{EX}> . own:p1 a own:Petition ."""
ACCEPTED_ABOX = f"""@prefix own: <{EX}> .
own:p1 a own:Petition ; own:petitioner own:alice .
"""
SOURCE = PromptSource(
    repository="HisQu/test", commit_sha="a" * 40,
    path="prompts/default/rg_modelling_v1.yaml", scope="default",
)


def rdf_input(path: str, value: str) -> RdfInput:
    return RdfInput(path, value.encode(), utf8_sha256(value))


def source_document(identity: str, text: str) -> SourceDocument:
    document = document_reference(
        project_id="rg", corpus_id="corpus", document_id=identity,
        revision="v1", text=text,
    )
    return SourceDocument(
        source_id=identity, document=document, text=text,
        segments=(segment_reference(
            document=document, segment_id="all", text=text, start=0, end=len(text),
        ),),
    )


def modelling_base() -> ValidationInput:
    tbox = rdf_input("own.ttl", TBOX)
    imported = rdf_input("imported.ttl", IMPORTED_TBOX)
    manifest = SnapshotManifest.model_validate_json(json.dumps({
        "root_module_ids": ["own", "imported"], "import_edges": [],
        "modules": [{
            "module_id": "own", "ontology_iri": EX + "ontology",
            "declaration_present": True,
            "tbox": {
                "repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": tbox.path, "sha256": tbox.sha256, "blob_sha": "b" * 40,
            },
            "artifacts": [],
        }, {
            "module_id": "imported", "ontology_iri": "https://external.test/ontology",
            "declaration_present": True,
            "tbox": {
                "repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": imported.path, "sha256": imported.sha256, "blob_sha": "b" * 40,
            },
            "artifacts": [],
        }],
    }))
    cq = CompetencyQuestion(
        cq_id="known", question="Does a petition exist?", origin="human",
        revision="review:1", module_id="own", scope="document",
        query=f"ASK {{ ?s a <{EX}Petition> }}",
        expected=ExpectedAnswer("review:1", ask=True),
        reviewed_revision="review:1", source_commit_sha="a" * 40,
    )
    fixture = RegressionFixture(
        "accepted-1", rdf_input("accepted.ttl", ACCEPTED_ABOX), "review:1",
        {"known": ExpectedAnswer("review:1", ask=True)},
    )
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(tbox, imported), abox=rdf_input("base-example.ttl", ABOX), cqs=(cq,),
        policy=ValidationPolicy(), manifest_json=manifest.model_dump_json().encode(),
        accepted_examples=(fixture,),
    )


def modelling_inputs(**updates: object) -> ModellingInput:
    base = modelling_base()
    values: dict[str, object] = {
        "project_id": "rg", "branch": "proposal",
        "intent": "Model petitioners in both documents.",
        "sources": (source_document("s1", "Alice petitioned."),
                    source_document("s2", "Bob petitioned.")),
        "snapshot": DatamodelSnapshotRef(
            commit_sha="a" * 40, closure_sha256=base.closure_sha256,
        ),
        "selection": CompletionSelection(provider="test", model="test"),
        "configuration_sha256": "c" * 64, "base": base,
        "target_module_path": "own.ttl", "target_module_id": "own",
        "owned_namespaces": (EX,), "target_shapes_path": "own-shapes.ttl",
        "context_text": "Petition is a class in the pinned module.",
        "index_identity_sha256": "d" * 64,
        "feedback_limit": 0, "request_token_budget": 100_000,
    }
    values.update(updates)
    return ModellingInput.model_validate(values)


def plan_response() -> str:
    return json.dumps({
        "summary": "The documents name petitioners, but the model is a proposal.",
        "questions": [{
            "id": "q1", "question": "Who petitioned?",
            "rationale": "The intent asks for petitioners.",
        }],
    })


def model_response(**updates: object) -> str:
    value: dict[str, object] = {
        "summary": "Add a petitioner relation; source evidence identifies Alice.",
        "tbox": (
            f"@prefix own: <{EX}> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "own:Petition a owl:Class . own:petitioner a owl:ObjectProperty .\n"
        ),
        "abox": (
            f"@prefix own: <{EX}> .\n"
            "own:p1 a own:Petition ; own:petitioner own:alice .\n"
        ),
        "shapes": (
            f"@prefix own: <{EX}> .\n"
            "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
            "own:PetitionShape a sh:NodeShape ; sh:targetClass own:Petition ; "
            "sh:property [ sh:path own:petitioner ; sh:minCount 1 ] .\n"
        ),
        "queries": [{
            "question_id": "q1", "query": f"ASK {{ ?p <{EX}petitioner> ?who }}",
        }],
        "evidence": [{
            "subject_iri": EX + "p1", "predicate_iri": EX + "petitioner",
            "object": {"kind": "uri", "value": EX + "alice"},
            "source_id": "s1", "segment_id": "all", "start": 0, "end": 5,
            "quote": "Alice", "basis": "explicit",
        }],
    }
    value.update(updates)
    return json.dumps(value)


