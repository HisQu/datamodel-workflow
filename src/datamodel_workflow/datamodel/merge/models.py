"""Shared merge review values and errors, without I/O."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol
from typing import Any
from rdflib import Graph
from ontology_merging.model import OntologyEntitySet, OntologyDocument, OperationScope


from datamodel_workflow.core.errors import InvalidRequest


class MergeReviewError(InvalidRequest):
    pass


@dataclass(frozen=True, slots=True)
class TargetOntologyContext:
    version: str
    document: OntologyDocument
    graph: Graph
    entities: OntologyEntitySet
    default_document_id: str
    operation_scope: OperationScope = field(default_factory=OperationScope)
    owned_document_ids: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        owners = self.writable_document_ids()
        if (
            not owners
            or len(owners) != len(set(owners))
            or not set(owners) <= set(self.document.document_ids())
            or self.default_document_id not in owners
        ):
            raise MergeReviewError(
                "Writable target documents must be unique members of the selected ontology.",
                code="ontology.merge.target.documents_invalid",
            )
        if self.graph is not self.document.combined_graph:
            raise MergeReviewError(
                "Target graph must be the selected ontology document's combined graph.",
                code="ontology.merge.target.graph_mismatch",
            )

    def writable_entities(self) -> OntologyEntitySet:
        owners = set(self.writable_document_ids())
        return OntologyEntitySet(
            source_path=self.entities.source_path,
            entities=tuple(
                entity
                for entity in self.entities.entities
                if self.document.entity_definitions.get(entity.iri, frozenset())
                and self.document.entity_definitions[entity.iri] <= owners
                and self.operation_scope.includes(entity.iri)
            ),
        )

    def writable_document_ids(self) -> tuple[str, ...]:
        return (
            self.document.document_ids()
            if self.owned_document_ids is None
            else self.owned_document_ids
        )


@dataclass(frozen=True, slots=True)
class MergeApplyResult:
    response: dict[str, Any]
    edited_snippet_turtle: str | None = None
    edited_abox_turtle: str | None = None


@dataclass(frozen=True, slots=True)
class MergeDebugPaths:
    decisions_path: str
    merged_ontology_path: str


class MergeDebugWriter(Protocol):
    """An adapter persists serialized debug artifacts outside the merge capability."""

    def write_decisions(self, regest_id: str, version: str, content: bytes) -> str: ...

    def write_merge(
        self,
        regest_id: str,
        version: str,
        target_version: str,
        decisions: bytes,
        merged_turtle: bytes,
    ) -> MergeDebugPaths: ...
