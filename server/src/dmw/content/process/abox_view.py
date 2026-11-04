"""How a project's instance data is laid out on screen, as data (abox-view.md AB-5): an
`artifact` of schema `dmw-abox-view/1` (`application/json`), which the project binds to the role
`abox_view` (PG-5), for example:

    {"evidence": {"classes": ["https://example.invalid/terms#Mention"],
                  "properties": ["https://example.invalid/terms#status"]}}

`evidence` names the layer that anchors a statement in its text rather than saying what the
text says: an individual of one of `classes`, or of a class under one by the data model's
parents, and a row of one of `properties`. The web app's `layOutStatement` folds that layer
under the statement; a project that binds no profile sees every row, as before. DMW names no
project's classes: each project writes its own profile.

Pure: the model and the rules on its values.
"""

from __future__ import annotations

from typing import Final, Self

from pydantic import Field, model_validator

from dmw.content.process.definition_values import DefinitionModel
from dmw.content.process.label_lists import AbsoluteIri

ABOX_VIEW_SCHEMA: Final = "dmw-abox-view/1"
MAXIMUM_EVIDENCE_TERMS: Final = 50
"""Classes, and properties, a profile names: a few layers of a data model, not its terms."""


class EvidenceLayer(DefinitionModel):
    classes: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)
    properties: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)

    @model_validator(mode="after")
    def _names_each_term_once_and_some(self) -> Self:
        if not self.classes and not self.properties:
            message = "the evidence layer names no class and no property"
            raise ValueError(message)
        for terms in (self.classes, self.properties):
            if len(set(terms)) != len(terms):
                message = "the evidence layer names a term twice"
                raise ValueError(message)
        return self


class AboxView(DefinitionModel):
    evidence: EvidenceLayer
