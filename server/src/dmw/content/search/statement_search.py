"""The search in what documents' statements say (F141; the colleague who built v1's regest
search called it the T-/A-box search): pure, from the query and the attachments already
read to the documents that match.

A project's statements are few and read with every search anyway, so they are matched in
memory with the hit locator, as artifact search matches a model version's few items, not
indexed. A phrase stays within one statement; the words may come from several of the
document's statements.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.content.search.matching import matched_terms, text_matches

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.search.attached import DocumentAttachments, DocumentRestriction
    from dmw.content.search.query import SearchQuery
    from dmw.kernel.ids import ItemId


@dataclass(frozen=True, slots=True)
class StatementMatch:
    statement: str
    """The document's statement that matches most terms: the hit's snippet."""
    matched_terms: int


def statement_matches(
    query: SearchQuery,
    attachments: Mapping[ItemId, DocumentAttachments],
    restriction: DocumentRestriction | None,
    *,
    accepted_only: bool,
) -> dict[ItemId, StatementMatch]:
    """The documents the attached-data filter leaves whose statements say the query's words;
    with `accepted_only`, accepted statements alone."""
    found: dict[ItemId, StatementMatch] = {}
    for document, attached in attachments.items():
        texts = sorted(attached.texts_counted(accepted_only=accepted_only))
        if texts and text_matches(query, texts):
            statement = max(texts, key=lambda each: matched_terms(query, each))
            found[document] = StatementMatch(statement, matched_terms(query, statement))
    kept = _within(frozenset(found), restriction)
    return {document: match for document, match in found.items() if document in kept}


def _within(
    documents: frozenset[ItemId], restriction: DocumentRestriction | None
) -> frozenset[ItemId]:
    """The documents the attached-data filter leaves."""
    if isinstance(restriction, OnlyDocuments):
        return documents & restriction.item_ids
    if isinstance(restriction, ExceptDocuments):
        return documents - restriction.item_ids
    return documents
