"""What someone would hold in a project once in some groups, as an invitation's and a join
link's holder sees it before saying yes (F133): the grants, the groups that give them, and the
ontology's words for the kinds they curate, since the holder may not be signed in yet.

No `from __future__ import annotations`: FastAPI reads response models at runtime.
"""

from collections.abc import Mapping
from dataclasses import replace

from pydantic import Field

from dmw.accounts import GroupId, OfferedAccess
from dmw.api.process_term_words import ProcessTermsBody
from dmw.api.routes.accounts.access.bodies import GrantBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.content.public.process import packaged_term_words


class OfferedHoldingBody(ResponseBody):
    """What an invitation's account, or a join link's joiner, will hold in the project (F133):
    through the groups it puts them into (permissions revision 3)."""

    grants: list[GrantBody]
    groups: list[str] = Field(description="The groups that give something there, by name.")
    curated_kinds: list[str]

    @classmethod
    def of(cls, holding: OfferedAccess, names: Mapping[GroupId, str]) -> "OfferedHoldingBody":
        return cls(
            grants=[GrantBody.of(grant) for grant in sorted(holding.grants, key=str)],
            groups=[names[group_id] for group_id in holding.groups if group_id in names],
            curated_kinds=sorted(grant.kind.name for grant in holding.grants if grant.kind),
        )


def kind_words_for(holding: OfferedAccess | None) -> ProcessTermsBody:
    """The packaged ontology's words for the item kinds `holding` curates, nothing else of it."""
    kinds = (
        frozenset()
        if holding is None
        else {grant.kind.name for grant in holding.grants if grant.kind}
    )
    words = packaged_term_words()
    item_kinds = {kind: iri for kind, iri in words.item_kinds.items() if kind in kinds}
    classes = set(item_kinds.values())
    return ProcessTermsBody.of(
        replace(
            words,
            terms=tuple(term for term in words.terms if term.iri in classes),
            item_kinds=item_kinds,
            step_kinds={},
        )
    )
