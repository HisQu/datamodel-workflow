"""A document's content annotation sets, for its page (F84 D-02).

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.content.public.services import AnnotationSetState, DocumentAnnotationSet


class DocumentAnnotationSetBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reference: str = Field(description="The artifact version: `<item id>@<blob id>`.")
    name: str
    state: AnnotationSetState
    change_set_id: str | None = Field(description="For a proposed set: its change set.")
    origin: list[str] = Field(
        description="For a proposed set: the Thread entries (`<thread>#<entry>`) it was saved from."
    )
    content: JsonValue = Field(
        description="The `dmw-annotation-set/1` content: `document`, `label_list`, `annotations`."
    )

    @classmethod
    def of(cls, found: DocumentAnnotationSet) -> Self:
        return cls(
            reference=str(found.reference),
            name=found.name,
            state=found.state,
            change_set_id=str(found.change_set_id) if found.change_set_id is not None else None,
            origin=[str(entry) for entry in found.origin],
            content=found.content,
        )


class DocumentAnnotationSetListBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[DocumentAnnotationSetBody] = Field(
        description="The merged sets, then the proposed ones."
    )
