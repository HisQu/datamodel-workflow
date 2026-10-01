"""Recorded corpus corrections and activations, using the existing revision authority."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict
from rdflib import Graph, URIRef
from rdflib.namespace import PROV

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    ResourceNotFound,
    stored_data_errors,
)
from ..provenance import RecordedEvent, document, emit_recorded_event, entity, person
from ..rdf import RdfInput, canonical_rdf_input
from datamodel_workflow.core.text_references import TextSha256
from .imports.service import ImportService
from .models import CorpusScope, SourceRevision


class ActivationReview(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    import_id: str
    project_id: str
    corpus_id: str
    owner_id: str
    preview_sha256: TextSha256
    source_sha256: TextSha256
    recipe_sha256: TextSha256
    visibility_version: int


class ActivationReceipt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    project_id: str
    corpus_id: str
    owner_id: str
    generation_id: str
    source_key: str
    page_digest: TextSha256
    preview_sha256: TextSha256
    visibility_version: int
    activated_at: datetime
    review: ActivationReview


async def load_import_activation(
    imports: ImportService,
    scope: CorpusScope,
    owner_id: str,
    import_id: str,
) -> ActivationReceipt:
    """A staged preview has no activation authority; only its committed receipt does."""
    manifest = await imports.reviewer.manifest(scope, owner_id, import_id)
    if manifest.get("kind") != "generation":
        raise ResourceNotFound("activated generation not found")
    raw = await imports.receipts.find_one(
        {
            "_id": import_id,
            **imports.reviewer.identity(scope, owner_id),
        }
    )
    if raw is None:
        raise ResourceNotFound("activation receipt not found")
    with stored_data_errors():
        receipt = ActivationReceipt.model_validate(raw)
        review = receipt.review
        identity = (scope.project_id, scope.corpus_id, owner_id, import_id)
        if (
            (
                receipt.project_id,
                receipt.corpus_id,
                receipt.owner_id,
                receipt.generation_id,
            )
            != identity
            or (review.project_id, review.corpus_id, review.owner_id, review.import_id)
            != identity
            or receipt.source_key != manifest["source_key"]
            or receipt.page_digest != manifest["page_digest"]
            or review.source_sha256 != manifest["source_sha256"]
            or review.recipe_sha256 != manifest["recipe_sha256"]
            or receipt.preview_sha256 != review.preview_sha256
            or receipt.visibility_version != review.visibility_version + 1
            or receipt.preview_sha256
            != imports.reviewer.generation_preview_sha256(
                manifest,
                manifest["expected_source_manifest_id"],
                review.visibility_version,
            )
        ):
            raise IntegrityViolation(
                "activation receipt differs from its recorded generation review"
            )
        return receipt


def corpus_events_input(facts: SourceRevision | ActivationReceipt) -> RdfInput:
    """Project facts into the shared finite event mapping without emitting private payloads."""
    with stored_data_errors():
        graph = Graph()
        kind: Literal["source_correction", "import_activation"]
        inputs: tuple[URIRef, ...]
        identity: tuple[str | int, ...]
        if isinstance(facts, SourceRevision):
            if facts.origin != "manual":
                raise ResourceNotFound("manual correction not found")
            reference = facts.document
            project_id = reference.project_id
            if utf8_sha256(facts.text) != reference.text_sha256:
                raise IntegrityViolation(
                    "source correction differs from its recorded text hash"
                )
            output = document(graph, project_id, reference)
            inputs = ()
            if facts.parent is not None:
                if (
                    facts.parent.project_id,
                    facts.parent.corpus_id,
                    facts.parent.document_id,
                ) != (reference.project_id, reference.corpus_id, reference.document_id):
                    raise IntegrityViolation(
                        "source correction parent differs from its document"
                    )
                parent = document(graph, project_id, facts.parent)
                inputs = (parent,)
                graph.add((output, PROV.wasRevisionOf, parent))
            identity = (
                reference.corpus_id,
                reference.document_id,
                reference.revision,
                reference.text_sha256,
            )
            actor_id, created_at = facts.author_id, facts.created_at
            kind = "source_correction"
        else:
            project_id = facts.project_id
            identity = (facts.corpus_id, facts.generation_id, facts.preview_sha256)
            output = entity(
                graph, project_id, "corpus-activation", identity, facts.preview_sha256
            )
            inputs = tuple(
                entity(graph, project_id, role, checksum, checksum)
                for role, checksum in (
                    ("import-pages", facts.page_digest),
                    ("import-source", facts.review.source_sha256),
                    ("import-recipe", facts.review.recipe_sha256),
                    ("import-review", facts.preview_sha256),
                )
            )
            actor_id, created_at = facts.owner_id, facts.activated_at
            kind = "import_activation"
        emit_recorded_event(
            graph,
            RecordedEvent(
                kind=kind,
                project_id=project_id,
                identity=identity,
                output=output,
                inputs=inputs,
                actor=person(graph, project_id, actor_id),
                created_at=created_at,
            ),
        )
        return canonical_rdf_input("provenance.nt", graph, format="nt")
