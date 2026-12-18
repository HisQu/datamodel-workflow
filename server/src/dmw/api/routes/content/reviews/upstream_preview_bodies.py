"""The bodies of an import's dry run (#289): what importing a version would change, break and be
refused for, before anyone starts it. Its parts are the review's own bodies."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import TermChangeBody
from dmw.api.routes.content.project_content.ontology_bodies import UpstreamVersionBody
from dmw.api.routes.content.reviews.conflict_check_bodies import FindingItemBody
from dmw.api.routes.content.reviews.merge_block_bodies import DocumentViewBlockBody
from dmw.api.routes.content.reviews.review_bodies import ModuleUpdateBody

if TYPE_CHECKING:
    from dmw.content.public.services import BrokenItem, UpstreamPreview


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class BrokenItemBody(_Body):
    """An item the import leaves as it is that names terms the import removes or renames."""

    item: FindingItemBody
    terms: list[str] = Field(description="The removed terms it names, by IRI.")
    renamed_to: list[str | None] = Field(
        description="Per term, its new IRI where the import renames it; null where it is gone."
    )

    @classmethod
    def of(cls, broken: BrokenItem) -> Self:
        return cls(
            item=FindingItemBody.of(broken.item),
            terms=list(broken.terms),
            renamed_to=list(broken.renamed_to),
        )


class UpstreamPreviewBody(_Body):
    """What importing a version would do, read as its review would read it; nothing is
    proposed or stored. `current` when the pins name that version already."""

    current: bool
    commit: str | None = Field(description="The upstream commit read; null with `current`.")
    module_updates: list[ModuleUpdateBody] = Field(default_factory=list)
    term_changes: list[TermChangeBody] = Field(default_factory=list)
    broken: list[BrokenItemBody] = Field(
        default_factory=list,
        description="Items the import leaves as they are that name a term it removes.",
    )
    other_uses: int = Field(
        default=0,
        description="Items the import leaves as they are that use a term whose meaning it "
        "changes otherwise; its review lists them.",
    )
    document_view: list[DocumentViewBlockBody] = Field(
        default_factory=list,
        description="What its merge would refuse in the document view the project binds.",
    )

    @classmethod
    def of(cls, preview: UpstreamPreview | None) -> Self:
        if preview is None:
            return cls(current=True, commit=None)
        return cls(
            current=False,
            commit=preview.commit,
            module_updates=[ModuleUpdateBody.of(update) for update in preview.module_updates],
            term_changes=[TermChangeBody.of(change) for change in preview.term_changes],
            broken=[BrokenItemBody.of(broken) for broken in preview.broken],
            other_uses=preview.other_uses,
            document_view=[DocumentViewBlockBody.of(block) for block in preview.document_view],
        )


class UpstreamVersionReadBody(UpstreamVersionBody):
    """What a line names, as the import reads it, and, when asked, what importing it would do."""

    preview: UpstreamPreviewBody | None = Field(
        default=None, description="What importing it would do; null unless asked (`preview`)."
    )
