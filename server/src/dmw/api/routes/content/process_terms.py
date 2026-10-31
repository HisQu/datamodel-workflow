"""The words of the DMW process ontology's terms (V23, AR-07): each term's labels and
definitions in every language the ontology gives, and the class of each item kind and step
kind. The web app reads it once and names data types, item kinds and step kinds by it, so
the words live in the ontology alone. Anyone signed in may read the server's own release: it
describes DMW itself, not a project. With a project and a version it is the release that
version's pinned closure uses (its DMW basis or a replacement, F73, M-3), for whoever may read
the project.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.process import KIND_AXES, CoreTermWords, packaged_term_words, term_words
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId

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
            },
        )


@process_terms_router.get(
    "/process-terms",
    summary="The labels and definitions of the DMW process ontology's terms",
    responses=CONTENT_READ_RESPONSES,
)
async def read_process_terms(
    caller: Caller,
    project: Annotated[
        str | None, Query(description="Read the ontology a version of this project uses.")
    ] = None,
    version: Annotated[
        str | None, Query(description="Commit ID of that version; the latest if none.")
    ] = None,
) -> ProcessTermsBody:
    if project is None:
        if version is not None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A version needs its project.",
                details={"field": "project", "rule": "required"},
            )
        return ProcessTermsBody.of(packaged_term_words())
    project_id = ProjectId.parse(project)
    await caller.require(Action.READ_PROJECT, project_id)
    core = await caller.content.model_closures.core(await caller.model_version(project_id, version))
    return ProcessTermsBody.of(term_words(core))
