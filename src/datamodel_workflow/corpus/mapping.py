"""Declarative source-field mapping into the existing sourced extraction proposal."""

from __future__ import annotations

from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.corpus.applicability import RecipeApplicability


def _absolute_iri(value: str) -> str:
    if not urlsplit(value).scheme or any(
        char.isspace() or char in '<>"{}|\\^`' for char in value
    ):
        raise ValueError("mapping terms must be absolute IRIs")
    return value


class MappingField(FrozenModel):
    """One exact source segment, literal conversion and authored semantic decision."""

    segment_id: str = Field(min_length=1, max_length=200)
    predicate_iri: str = Field(min_length=1, max_length=2000)
    datatype: Literal["string", "integer", "decimal", "date", "boolean"] = "string"
    language: str | None = Field(default=None, pattern=r"^[a-zA-Z]+(?:-[a-zA-Z0-9]+)*$")
    transform: Literal["identity", "trim"] = "identity"
    missing: Literal["reject", "omit"] = "reject"
    null_values: tuple[str, ...] = Field(default=("",), max_length=20)
    rationale: str = Field(min_length=1, max_length=2000)

    _predicate = field_validator("predicate_iri")(_absolute_iri)

    @model_validator(mode="after")
    def literal_contract(self) -> Self:
        if self.language is not None and self.datatype != "string":
            raise ValueError("only string mappings can select a language")
        if not self.rationale.strip():
            raise ValueError("mapping requires its authored semantic rationale")
        return self


class MappingRecipe(FrozenModel):
    """Content-addressed recipe; review authority is supplied by its owning release."""

    version: Literal[1] = 1
    recipe_id: str = Field(min_length=1, max_length=200)
    revision: str = Field(min_length=1, max_length=200)
    applicability: RecipeApplicability | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    subject_namespace: str = Field(min_length=1, max_length=2000)
    class_iri: str = Field(min_length=1, max_length=2000)
    class_evidence_segment_id: str = Field(min_length=1, max_length=200)
    class_rationale: str = Field(min_length=1, max_length=2000)
    fields: tuple[MappingField, ...] = Field(min_length=1, max_length=100)

    _terms = field_validator("subject_namespace", "class_iri")(_absolute_iri)

    @model_validator(mode="after")
    def authored_identity(self) -> Self:
        if not self.subject_namespace.endswith(("/", "#")):
            raise ValueError("instance namespace must end in / or #")
        if not self.class_rationale.strip():
            raise ValueError("class mapping requires its authored semantic rationale")
        addresses = [(field.segment_id, field.predicate_iri) for field in self.fields]
        if len(addresses) != len(set(addresses)):
            raise ValueError("mapping repeats one source-field/property rule")
        return self

    @property
    def sha256(self) -> str:
        return json_sha256(self.model_dump(mode="json"))
