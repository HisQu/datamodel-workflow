"""Reference vocabularies: the vocabularies a project consults but never imports, bound by
the role `reference_vocabularies` (checks.md TA-1).

An `artifact` of schema `dmw-reference-vocabularies/1` (`application/json`) names each
vocabulary, the artifact that holds it, and the properties that hold its trigger forms:

    {"description": "…",
     "vocabularies": [{"name": "Historians' taxonomy", "artifact": "<item id>",
                       "trigger_properties": ["https://…#sourceForm"]}]}

Checks and tools read the artifact: a Markdown artifact whose fenced `turtle` block is the
vocabulary (`vocabulary_turtle`, the one place that cuts it out). A tool reads it by
reference, whatever its size (`reference_vocabularies@1`). `path` and `sha256`, which named
a copy in a host's workspace (campaign finding RGC-14), are retired: optional, read by
nothing. Without `trigger_properties`, the
project's own trigger properties (its `term_properties` role) are used; an empty list
means the vocabulary has none.

Pure: the model and the rules on its values.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field, StringConstraints

from dmw.content.process.definition_values import DefinitionModel, DefinitionText
from dmw.content.process.label_lists import AbsoluteIri
from dmw.kernel.reference_texts import ItemIdText

if TYPE_CHECKING:
    from dmw.content.process.artifacts import ArtifactContent

REFERENCE_VOCABULARIES_SCHEMA: Final = "dmw-reference-vocabularies/1"
REFERENCE_VOCABULARIES_ROLE: Final = "reference_vocabularies"
TRIGGER_PROPERTY_ROLE: Final = "trigger"
"""The term properties role (`dmw-term-properties/1`) whose properties hold trigger forms."""
MAXIMUM_REFERENCE_VOCABULARIES: Final = 4
_TURTLE_BLOCK: Final = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[ \t]*turtle[ \t]*\r?\n(?P<turtle>.*?)^(?P=fence)[ \t]*\r?$",
    re.MULTILINE | re.DOTALL,
)


class ReferenceVocabulary(DefinitionModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    artifact: ItemIdText
    path: Annotated[str, StringConstraints(pattern=r"^[^/\\:][^\\:]{0,499}$")] | None = None
    """Retired: a copy in a host's workspace (RGC-14). Nothing reads it; older descriptors stay
    valid."""
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None
    """Retired with `path`."""
    trigger_properties: tuple[AbsoluteIri, ...] | None = Field(default=None, max_length=20)


class ReferenceVocabularies(DefinitionModel):
    description: DefinitionText | None = None
    vocabularies: tuple[ReferenceVocabulary, ...] = Field(
        min_length=1, max_length=MAXIMUM_REFERENCE_VOCABULARIES
    )


def vocabulary_turtle(artifact: ArtifactContent) -> str | None:
    """The vocabulary a Markdown artifact holds in its first fenced `turtle` block; `None` if
    it has none."""
    if not isinstance(artifact.content, str):
        return None
    found = _TURTLE_BLOCK.search(artifact.content)
    return None if found is None else found.group("turtle")
