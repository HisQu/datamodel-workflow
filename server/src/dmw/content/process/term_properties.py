"""Term properties: which annotation properties a project uses for what, as data
(processes.md, As built: Bindings).

An `artifact` of schema `dmw-term-properties/1` (`application/json`) maps a role to the
annotation properties that play it, for example:

    {"roles": {"trigger": ["https://example.invalid/terms#sourceForm",
                           "https://example.invalid/terms#alternateForm"],
               "example": ["http://www.w3.org/2004/02/skos/core#example"]}}

Role names are the reading tool's or step's business; DMW only checks the shape. An
`ontology_terms@3` selector reads every property of every role from such an artifact
(`annotation_properties_from`), so a step names no corpus's IRIs, and a tool reads the
same artifact as an `item` input to tell the roles apart. The label rule set
(`dmw-label-rules/1`, label-lists.md L-2) is the later home of trigger and example
properties; until it is built, this artifact holds them.
"""

from __future__ import annotations

from typing import Annotated, Final, Self

from pydantic import Field, model_validator

from dmw.content.process.definition_values import DefinitionModel, KeyName
from dmw.content.process.label_lists import AbsoluteIri

TERM_PROPERTIES_SCHEMA: Final = "dmw-term-properties/1"
MAXIMUM_TERM_PROPERTIES: Final = 50
"""As many annotation properties as term cards carry from one selector."""


class TermProperties(DefinitionModel):
    roles: dict[KeyName, Annotated[tuple[AbsoluteIri, ...], Field(min_length=1)]] = Field(
        min_length=1, max_length=20
    )

    @model_validator(mode="after")
    def _properties_fit_one_selector(self) -> Self:
        if len(self.properties) > MAXIMUM_TERM_PROPERTIES:
            message = f"the roles name more than {MAXIMUM_TERM_PROPERTIES} annotation properties"
            raise ValueError(message)
        return self

    @property
    def properties(self) -> tuple[str, ...]:
        """Every role's properties, once each, in role and list order."""
        return tuple(dict.fromkeys(iri for properties in self.roles.values() for iri in properties))
