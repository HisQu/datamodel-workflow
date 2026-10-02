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
from ..provenance.recorded_events import (
    RecordedEvent,
    document,
    emit_recorded_event,
    entity,
    person,
)
from ..rdf.graphs import RdfInput, canonical_rdf_input
from datamodel_workflow.core.text_references import TextSha256
from .models import SourceRevision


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
