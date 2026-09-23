"""Explicit roles and source ownership for ontology context selection."""

from __future__ import annotations

import re
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator
from rdflib.namespace import OWL, RDF, RDFS, SKOS


def _iri(value: str) -> str:
    parts = urlsplit(value)
    if not value or parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError(f"expected absolute HTTP(S) IRI: {value!r}")
    if any(character.isspace() for character in value):
        raise ValueError(f"IRI contains whitespace: {value!r}")
    return value


class ModuleOwnership(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    module_id: str
    ontology_iri: str
    repository: str
    path: str
    owned_namespaces: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", self.module_id) is None:
            raise ValueError("module_id must be a stable lowercase ID")
        _iri(self.ontology_iri)
        if re.fullmatch(
            r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository
        ) is None or any(part in {".", ".."} for part in self.repository.split("/")):
            raise ValueError("repository must be owner/repo")
        if (
            not self.path
            or self.path != self.path.strip()
            or "\\" in self.path
            or ":" in self.path
            or any(part in {"", ".", ".."} for part in self.path.split("/"))
        ):
            raise ValueError("path must be repository-relative")
        for namespace in self.owned_namespaces:
            _iri(namespace)
            if not namespace.endswith(("/", "#")):
                raise ValueError("owned namespace must end in / or #")
        if len(set(self.owned_namespaces)) != len(self.owned_namespaces):
            raise ValueError("owned namespaces must be unique")
        return self


class KnowledgeConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    modules: tuple[ModuleOwnership, ...] = Field(min_length=1)
    label_predicates: tuple[str, ...] = (str(RDFS.label), str(SKOS.prefLabel))
    definition_predicates: tuple[str, ...] = (str(SKOS.definition),)
    example_predicates: tuple[str, ...] = ()
    edge_predicates: tuple[str, ...] = (
        str(RDFS.subClassOf),
        str(RDFS.subPropertyOf),
        str(RDFS.domain),
        str(RDFS.range),
    )
    term_types: tuple[str, ...] = (
        str(OWL.Class),
        str(RDFS.Class),
        str(OWL.ObjectProperty),
        str(OWL.DatatypeProperty),
        str(OWL.AnnotationProperty),
        str(RDF.Property),
    )
    annotation_class_iris: tuple[str, ...] = ()
    max_seed_terms: int = Field(default=20, ge=1, le=100)
    max_neighbors_per_term: int = Field(default=4, ge=0, le=50)
    max_expanded_terms: int = Field(default=80, ge=1, le=500)
    small_model_token_threshold: int = Field(default=1500, ge=1)

    @model_validator(mode="after")
    def validate_iris_and_ownership(self) -> Self:
        if len({module.module_id for module in self.modules}) != len(self.modules):
            raise ValueError("knowledge module IDs must be unique")
        if len({(module.repository, module.path) for module in self.modules}) != len(
            self.modules
        ):
            raise ValueError("knowledge source files must have one module authority")
        for values in (
            self.label_predicates,
            self.definition_predicates,
            self.example_predicates,
            self.edge_predicates,
            self.term_types,
            self.annotation_class_iris,
        ):
            for value in values:
                _iri(value)
            if len(set(values)) != len(values):
                raise ValueError("knowledge IRI roles must not contain duplicates")
        return self
