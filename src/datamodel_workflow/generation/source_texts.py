"""Batch exact current RG source revisions for accepted example eligibility."""

from __future__ import annotations

from typing import Any, Sequence

from ..content_hash import utf8_sha256
from ..text_references import DocumentRef, document_reference


async def current_rg_texts(
    collection: Any,
    accepted: Sequence[DocumentRef],
    *,
    project_id: str,
    corpus_id: str,
) -> dict[DocumentRef, str]:
    """Read only WP5 eligible IDs in one bounded raw-corpus query.

    A stale accepted text revision is excluded, and no raw document outside the
    explicit project/corpus scope can become a returned candidate.
    """
    if len(accepted) > 10000:
        raise ValueError("accepted source batch exceeds 10000 documents")
    scoped = tuple(
        reference
        for reference in accepted
        if reference.project_id == project_id and reference.corpus_id == corpus_id
    )
    identifiers = sorted({reference.document_id for reference in scoped})
    if not identifiers:
        return {}
    cursor = collection.find(
        {"id": {"$in": identifiers}},
        {"id": 1, "header": 1, "subentries": 1},
    ).limit(len(identifiers) + 1)
    rows = await cursor.to_list(len(identifiers) + 1)
    if len(rows) > len(identifiers):
        raise ValueError("raw corpus contains duplicate document IDs")
    expected = {reference for reference in scoped}
    current: dict[DocumentRef, str] = {}
    seen: set[str] = set()
    for row in rows:
        identifier, header, subentries = (
            row.get("id"),
            row.get("header"),
            row.get("subentries"),
        )
        if (
            not isinstance(identifier, str)
            or identifier not in identifiers
            or identifier in seen
            or not isinstance(header, str)
            or not isinstance(subentries, list)
            or not all(isinstance(part, str) for part in subentries)
        ):
            raise ValueError("raw corpus returned an invalid or duplicate source")
        seen.add(identifier)
        text = "\n".join((header, *subentries))
        reference = document_reference(
            project_id=project_id,
            corpus_id=corpus_id,
            document_id=identifier,
            revision=utf8_sha256(text),
            text=text,
        )
        if reference in expected:
            current[reference] = text
    return current
