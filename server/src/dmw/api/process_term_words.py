"""The words of the DMW process ontology's terms as the API serves them (V23, AR-07): the body
of `GET /content/process-terms`, and the few an invitation's preview carries for a holder not
signed in yet (F133). Outside both route packages, so neither imports the other's routes."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.process import KIND_AXES, CoreTermWords
from dmw.content.public.project import ProjectItemKind


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TaggedTextBody(_Body):
    text: str
    language: str | None


class ProcessTermWordsBody(_Body):
    iri: str
    labels: list[TaggedTextBody]
    definitions: list[TaggedTextBody]


class StepKindAxesBody(_Body):
    needs_person: bool | None = Field(
        description="A person answers every step of the kind; `null` where its placement decides."
    )
    uses_llm: bool = Field(
        description="An LLM carries out part of every step of the kind; a tool step's plan says "
        "it for that step (`uses_llm`), from its tool's contract."
    )


class ProcessTermsBody(_Body):
    core: str = Field(description="The exact DMW process ontology read.")
    terms: list[ProcessTermWordsBody] = Field(
        description="Each `dmwp:` term and each literal type the ontology lists, by IRI."
    )
    item_kinds: dict[ProjectItemKind, str] = Field(description="The class of each item kind.")
    step_kinds: dict[str, str] = Field(
        description="The class of each step definition kind (`agent`, `human`, `tool`)."
    )
    step_kind_axes: dict[str, StepKindAxesBody] = Field(
        description="What each step kind alone implies on the two step axes (Johannes, 30 Oct): "
        "a kind's mark and the legend say it, and a card marks only what its kind doesn't."
    )

    @classmethod
    def of(cls, words: CoreTermWords) -> Self:
        return cls(
            core=words.core,
            terms=[
                ProcessTermWordsBody(
                    iri=term.iri,
                    labels=[TaggedTextBody(text=t.text, language=t.language) for t in term.labels],
                    definitions=[
                        TaggedTextBody(text=t.text, language=t.language) for t in term.definitions
                    ],
                )
                for term in words.terms
            ],
            item_kinds=dict(words.item_kinds),
            step_kinds=dict(words.step_kinds),
            step_kind_axes={
                kind: StepKindAxesBody(needs_person=axes.needs_person, uses_llm=axes.uses_llm)
                for kind, axes in KIND_AXES.items()
                if kind in words.step_kinds
            },
        )
