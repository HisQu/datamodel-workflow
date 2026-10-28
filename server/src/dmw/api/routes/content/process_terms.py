"""The words of the DMW process ontology's terms (V23, AR-07): each term's labels and
definitions in every language the ontology gives, and the class of each item kind and step
kind. The web app reads it once and names data types, item kinds and step kinds by it, so
the words live in the ontology alone. Anyone signed in may read it: it describes DMW itself,
not a project.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.accounts.dependencies import AUTHENTICATED_ROUTE_RESPONSES, CurrentPrincipal
from dmw.content.public.process import CoreTermWords, packaged_term_words
from dmw.content.public.project import ProjectItemKind

process_terms_router = APIRouter(prefix="/content", tags=["process ontology"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TaggedTextBody(_Body):
    text: str
    language: str | None


class ProcessTermWordsBody(_Body):
    iri: str
    labels: list[TaggedTextBody]
    definitions: list[TaggedTextBody]


class ProcessTermsBody(_Body):
    core: str = Field(description="The exact DMW process ontology read.")
    terms: list[ProcessTermWordsBody] = Field(
        description="Each `dmwp:` term and each literal type the ontology lists, by IRI."
    )
    item_kinds: dict[ProjectItemKind, str] = Field(description="The class of each item kind.")
    step_kinds: dict[str, str] = Field(
        description="The class of each step definition kind (`agent`, `human`, `tool`)."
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
        )


@process_terms_router.get(
    "/process-terms",
    summary="The labels and definitions of the DMW process ontology's terms",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_process_terms(
    principal: CurrentPrincipal,  # noqa: ARG001 - anyone signed in may read it
) -> ProcessTermsBody:
    return ProcessTermsBody.of(packaged_term_words())
