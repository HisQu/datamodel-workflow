"""Small exact-source fixtures checked by the production RDF and evidence checkers."""

import json
from copy import deepcopy
from dataclasses import replace
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.datamodel.snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.datamodel.design.checking import (
    DraftEditScope,
    EvidenceRequirements,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.datamodel.design.proposals import (
    AssertionRef,
    ModelProposal,
    PlanProposal,
    proposal_revision,
)
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.steps.kinds.context import (
    GuidelinesContext,
    InstructionContext,
    OntologyContext,
    SourcesContext,
)
from datamodel_workflow.steps.kinds.human import AcceptedRecord
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.datamodel.validation.models import (
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    RdfTerm,
    ValidationInput,
)

EX = "https://example.test/"
TBOX = f"@prefix ex: <{EX}> . @prefix owl: <http://www.w3.org/2002/07/owl#> . ex:Person a owl:Class . ex:name a owl:DatatypeProperty ."
ABOX = f'@prefix ex: <{EX}> . ex:alice a ex:Person ; ex:name "Alice" .'
SHAPES = f"@prefix ex: <{EX}> . @prefix sh: <http://www.w3.org/ns/shacl#> . ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] ."
SOURCE = PromptSource(
    repository="owner/model", commit_sha="a" * 40, path="recipe.yaml", scope="default"
)
SCOPE = ThreadScope(project_id="project", owner_id="owner")


def rdf(path, text):
    return RdfInput(path, text.encode(), utf8_sha256(text))


def source_document(identity="doc1"):
    text = "Alice"
    document = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id=identity,
        revision="v1",
        text=text,
    )
    return SourceDocument(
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


def model_response():
    return {
        "summary": "The exact source supplies the name Alice.",
        "tbox": TBOX,
        "abox": ABOX,
        "shapes": SHAPES,
        "queries": [
            {"question_id": "q1", "query": f'ASK {{ <{EX}alice> <{EX}name> "Alice" }}'}
        ],
        "evidence": [
            {
                "subject_iri": EX + "alice",
                "predicate_iri": EX + "name",
                "object": {"kind": "literal", "value": "Alice"},
                "source_id": "s1",
                "segment_id": "header",
                "start": 0,
                "end": 5,
                "quote": "Alice",
                "basis": "explicit",
            }
        ],
    }


def plan_response(annotations=True):
    value = {
        "summary": "Record the exact name.",
        "questions": [
            {
                "id": "q1",
                "question": "Is Alice named?",
                "rationale": "Test the selected source name.",
            }
        ],
    }
    if annotations:
        value["annotation_accounting"] = [
            {
                "annotation_id": "header.entity_1",
                "disposition": "used",
                "reason": "The name assertion records this exact value.",
            }
        ]
    return value


def scripted_service(responses):
    return CompletionService(
        MockAdapter(
            [
                CompletionResponse(
                    message=Message(
                        role="assistant",
                        content=value if isinstance(value, str) else json.dumps(value),
                    )
                )
                for value in responses
            ]
        )
    )


def ontology_context():
    catalogue_text = json.dumps({"schema_version": 1, "module_id": "core", "cqs": []})

    def pinned(path, text):
        content = text.encode()
        return PinnedSource(
            repository="owner/model",
            commit_sha="a" * 40,
            path=path,
            content=content,
            expected_blob_sha=git_blob_sha(content),
        )

    snapshot = build_snapshot(
        root_module_ids=("core",),
        modules=(
            ModuleSource(
                module_id="core",
                ontology_iri=EX + "ontology",
                tbox=pinned("core.ttl", TBOX),
                artifacts=(
                    ArtifactSource(role="shapes", source=pinned("shapes.ttl", SHAPES)),
                    ArtifactSource(
                        role="cqs", source=pinned("cqs.json", catalogue_text)
                    ),
                ),
            ),
        ),
    )
    base = ValidationInput(
        closure_sha256=snapshot.manifest.closure_sha256,
        manifest_json=snapshot.manifest.model_dump_json().encode(),
        cq_catalogues={
            "core": ContentInput(
                "cqs.json", catalogue_text.encode(), utf8_sha256(catalogue_text)
            )
        },
        modules=(rdf("core.ttl", TBOX),),
        abox=rdf("sample.ttl", ABOX),
        shapes=rdf("shapes.ttl", SHAPES),
        owned_terms=(EX + "Person", EX + "name"),
        unconstrained_terms={
            EX + "Person": "Membership is independently evidenced by the sample."
        },
        shapes_origin="reviewed",
        shapes_review_revision="review:1",
        current_sample_expectations={},
    )
    return OntologyContext(
        base=base,
        edit=DraftEditScope(
            target_module_path="core.ttl",
            target_shapes_path="shapes.ttl",
            owned_namespaces=(EX,),
        ),
        target_module_id="core",
        shape_modules=(rdf("shapes.ttl", SHAPES),),
    )


async def prepared(
    registry,
    name="ner_opa",
    documents=None,
    automation=None,
    bound_inputs=None,
    context=None,
    scope=SCOPE,
    extra_context=None,
    recipe=None,
    selection=None,
    limits=None,
    temperature=None,
):
    documents = documents or (source_document(),)
    context = context or ontology_context()
    if name in ("ner_opa", "cq_shacl"):
        revision = proposal_revision(
            PlanProposal.model_validate_json(
                json.dumps(plan_response(annotations=name == "ner_opa"))
            ),
            ModelProposal.model_validate_json(json.dumps(model_response())),
        )
        context = context.model_copy(
            update={
                "base": replace(
                    context.base,
                    current_sample_expectations={
                        f"proposal:{revision}:q1": ExpectedAnswer("review:1", ask=True)
                    },
                )
            }
        )
    values = {
        "ontology": context,
        "guidelines": GuidelinesContext(
            allowed_labels=("Person",), text="#### Label: Person"
        ),
        "instruction": InstructionContext(intent="Record the exact name"),
        "examples": {"groups": []},
        "policy": EvidenceRequirements(
            required_assertions=(
                AssertionRef(
                    subject_iri=EX + "alice",
                    predicate_iri=EX + "name",
                    object=RdfTerm("literal", "Alice"),
                ),
            )
        ),
    }
    values.update(extra_context or {})

    async def sources(request):
        return SourcesContext(
            documents=request.documents, header_text=request.documents[0].text
        ).model_dump(mode="json")

    def provider(value):
        async def provide(request):
            selected = value
            if isinstance(value, OntologyContext) and request.step.id == "verify_abox":
                selected = value.model_copy(
                    update={"base": replace(value.base, current_sample_expectations={})}
                )
            return (
                selected.model_dump(mode="json")
                if hasattr(selected, "model_dump")
                else selected
            )

        return provide

    return await prepare(
        recipe or bundled_recipe(name, SOURCE),
        documents,
        bound_inputs or {},
        automation or AutomationPolicy(),
        scope,
        DatamodelSnapshotRef(
            commit_sha="a" * 40, closure_sha256=context.base.closure_sha256
        ),
        selection or CompletionSelection(provider="test", model="test"),
        limits or RunLimits(feedback_limit=0, request_token_budget=100_000),
        {"sources": sources, **{key: provider(value) for key, value in values.items()}},
        registry=registry,
        temperature=temperature,
    )


async def accept_result(target, actor, operation):
    assert target.report.valid
    return AcceptedRecord(
        target=target.reference, actor_id=actor, operation_id=operation
    )


class Collection:
    def __init__(self):
        self.rows = {}

    async def insert_one(self, row, **kwargs):
        self.rows[row["_id"]] = deepcopy(row)

    async def find_one(self, query, **kwargs):
        return next(
            (
                deepcopy(row)
                for row in self.rows.values()
                if all(row.get(key) == value for key, value in query.items())
            ),
            None,
        )

    async def find_one_and_update(self, query, change, **kwargs):
        row = await self.find_one(query)
        if row is None:
            return None
        row.update(change.get("$set", {}))
        for key, amount in change.get("$inc", {}).items():
            row[key] += amount
        for key, value in change.get("$push", {}).items():
            row[key].append(value)
        self.rows[row["_id"]] = row
        return deepcopy(row)


class Database(dict):
    def __missing__(self, name):
        self[name] = Collection()
        return self[name]
