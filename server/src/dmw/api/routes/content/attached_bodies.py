"""The attached-data filters DMW's one search and the document lists take, and what each
document shows of its attached data (F88, F91). Kinds and states are named by their IRIs in
the DMW process ontology, so a client names them in its user's language from the ontology.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from typing import Final, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.corpus import (
    AttachedChoices,
    AttachedFilter,
    AttachedKind,
    AttachedWith,
    DocumentAttachments,
    LabelPlace,
    LabelRef,
    NothingAttached,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

NOTHING_ATTACHED: Final = "none"


class AttachedFilterFields(BaseModel):
    """Query fields shared by the search and the document lists."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    attached: list[str] = Field(
        default_factory=list,
        description="IRIs of DMW process ontology data classes (`dmwp:Annotation`, "
        "`dmwp:ExtractionResult`) each document must have attached; or `none` alone, for "
        "documents with nothing attached.",
    )
    label: list[str] = Field(
        default_factory=list,
        description="Labels (`<label list item ID>#<key>`) each document's annotations must use; "
        "`<segment type>:<label list item ID>#<key>` where they must lie in that kind of segment.",
    )
    term: list[str] = Field(
        default_factory=list,
        description="IRIs of model terms each document's attached data must use: its "
        "statements' classes and properties, or the terms its labels stand for.",
    )
    accepted_only: bool = Field(default=False, description="Count only accepted data.")

    def attached_filter(self) -> AttachedFilter | None:
        """The filter the fields state; `None` when they state none."""
        if NOTHING_ATTACHED in self.attached:
            if len(self.attached) > 1 or self.label or self.term:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "`attached=none` names documents with nothing attached; it takes no kind, "
                    "label or term beside it.",
                    details={"field": "attached"},
                )
            return NothingAttached(accepted_only=self.accepted_only)
        if not (self.attached or self.label or self.term or self.accepted_only):
            return None
        placed = [label for label in self.label if ":" in label.partition("#")[0]]
        return AttachedWith(
            kinds=frozenset(AttachedKind.of_iri(iri) for iri in self.attached),
            labels=frozenset(LabelRef.parse(label) for label in self.label if label not in placed),
            terms=frozenset(self.term),
            accepted_only=self.accepted_only,
            placed=frozenset(LabelPlace.parse(label) for label in placed),
        )


class AttachedFormBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str = Field(description="The data's class in the DMW process ontology.")
    state: str = Field(description="Its `dmwp:AttachmentState`: accepted or proposed.")


def attached_forms(attachments: DocumentAttachments | None) -> list[AttachedFormBody]:
    """A document's attached kinds, the most developed first; empty for a raw document."""
    if attachments is None:
        return []
    return [
        AttachedFormBody(kind=kind.iri.value, state=state.iri.value)
        for kind, state in attachments.forms
    ]


class AttachedKindCountBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str
    documents: int = Field(description="Documents with it attached.")


class AttachedLabelCountBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str = Field(description="`<label list item ID>#<key>`, as the `label` filter takes it.")
    label_list: str = Field(
        description="A version (`<item>@<blob>`) of its label list, to name the label by."
    )
    key: str
    documents: int
    segments: dict[str, int] = Field(
        description="Documents with the label per kind of segment it lies in, for a search "
        "limited to one."
    )


class AttachedTermCountBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    term: str = Field(description="The model term's IRI.")
    documents: int


class AttachedChoicesBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kinds: list[AttachedKindCountBody] = Field(description="The most developed first.")
    labels: list[AttachedLabelCountBody]
    stated_documents: int = Field(
        description="Documents whose attached statements say a text, for a search in them "
        "(`search_in=statements`)."
    )
    terms: list[AttachedTermCountBody]
    terms_named_at: str | None = Field(
        description="The model version (`<collection>@<commit>`) to name the terms by: the "
        "project's latest; null without project content."
    )

    @classmethod
    def of(cls, choices: AttachedChoices) -> Self:
        return cls(
            kinds=[
                AttachedKindCountBody(kind=kind.iri.value, documents=count)
                for kind, count in choices.kinds.items()
            ],
            labels=[
                AttachedLabelCountBody(
                    label=str(label),
                    label_list=str(choices.label_lists[label.label_list]),
                    key=label.key,
                    documents=count,
                    segments=dict(choices.label_segments.get(label, {})),
                )
                for label, count in choices.labels.items()
            ],
            stated_documents=choices.stated_documents,
            terms=[
                AttachedTermCountBody(term=term, documents=count)
                for term, count in choices.terms.items()
            ],
            terms_named_at=None if choices.terms_named_at is None else str(choices.terms_named_at),
        )
