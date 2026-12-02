"""Request and response bodies of the Workflow chooser's reads: the Workflows a start on these
bindings can follow, the ones started most recently (F28, F123), the annotation sets it may give
an annotations input (#230), and what holds every start.
They write nothing."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.project import AnnotationSetFit
from dmw.kernel import reference_texts
from dmw.threads import ThreadBindings

if TYPE_CHECKING:
    from dmw.content.public.project import AnnotationSetChoice

MAXIMUM_RECENT_CANDIDATES: Final = 500
"""The Workflow items one question about recent starts may name."""


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StartWorkflowsQuestionBody(_Body):
    bindings: ThreadBindings


class StartWorkflowsBody(_Body):
    workflows: list[str] = Field(
        description="The Workflow versions a start on these bindings can follow, in the "
        "listing's order: what the bindings put at hand fills their required context inputs, "
        "and started from entries, they take one of them (F28, F123)."
    )


class StartDecisionQuestionBody(_Body):
    workflow: reference_texts.VersionRefText
    bindings: ThreadBindings


class StartHoldBody(_Body):
    waits_for_curators: bool = Field(
        description="The project's curators change the named items first; otherwise it waits "
        "for its move, the open system change, to merge."
    )
    items: str = Field(description="The items the hold names, as a refused start names them.")
    change_set_id: str | None = Field(
        description="The open system change it waits for, where one is open: who may merge "
        "it is that change set's review's to say."
    )


class RecentWorkflowsQuestionBody(_Body):
    among: list[reference_texts.ItemIdText] = Field(
        max_length=MAXIMUM_RECENT_CANDIDATES,
        description="The Workflow items a list could show as recently used: only these are "
        "answered, so its own filters never hide an older start (F123).",
    )
    limit: int = Field(default=3, ge=1)


class RecentWorkflowsBody(_Body):
    workflows: list[str] = Field(
        description="Workflow item IDs of `among`, newest start first, each once; forks and "
        "free Threads start none (F123)."
    )


class AnnotationSetChoiceBody(_Body):
    reference: str = Field(
        description="The set's version, `<item id>@<blob id>`: the value an annotations input "
        "is given."
    )
    documents: list[str] = Field(description="The document versions it annotates.")
    label_list: str = Field(description="The label list version it was made with.")
    annotations: int = Field(description="How many annotations it holds.")
    fit: AnnotationSetFit = Field(
        description="Whether a Run on these bindings may use it, as module B decides it; "
        "only `fits` may be picked."
    )

    @classmethod
    def of(cls, choice: AnnotationSetChoice) -> Self:
        return cls(
            reference=str(choice.reference),
            documents=[str(document) for document in choice.basis.documents],
            label_list=str(choice.basis.label_list),
            annotations=choice.basis.annotations,
            fit=choice.fit,
        )


class AnnotationSetChoiceListBody(_Body):
    items: list[AnnotationSetChoiceBody] = Field(
        description="The sets on the bound documents: those that fit first, then the rest."
    )
