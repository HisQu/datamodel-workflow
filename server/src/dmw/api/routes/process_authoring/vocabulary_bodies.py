"""The capability vocabulary as the authoring forms read it (capabilities.md CAP-5): the
keys a step may require and a `capability_overrides` item may assert."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict

from dmw.kernel.capability_vocabulary import CapabilityValueType

if TYPE_CHECKING:
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CapabilityDefinitionBody(_Body):
    key: str
    type: CapabilityValueType
    description: str
    met_by_any: list[str]
    """A boolean requirement on this key is also met when one of these resolves to true."""


class CapabilityVocabularyBody(_Body):
    capabilities: list[CapabilityDefinitionBody]

    @classmethod
    def of(cls, vocabulary: CapabilityVocabulary) -> Self:
        return cls(
            capabilities=[
                CapabilityDefinitionBody(
                    key=definition.key,
                    type=definition.value_type,
                    description=definition.description,
                    met_by_any=list(definition.met_by_any),
                )
                for definition in vocabulary.definitions.values()
            ]
        )
