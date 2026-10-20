"""Possible duplicates among new process items: ordinary linked review findings. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.conflicts.model import ConflictFinding, ConflictLevel, FindingItem, FindingKind
from dmw.content.process.discovery.ranking import similarity

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.process.discovery.ranking import DiscoverableItem


def possible_duplicates(
    existing: Sequence[DiscoverableItem],
    proposed: Sequence[DiscoverableItem],
    *,
    threshold: float,
) -> tuple[ConflictFinding, ...]:
    """Check only creations, not edits; compare the new head with its current library.

    Content digests exclude storage identity. Script digests exclude tool headers;
    prompt digests normalise Unicode, case and whitespace. Lexical similarity uses
    token Dice on the name or description and the centrally configured threshold.
    """
    old_ids = {item.reference.item_id for item in existing}
    candidates = [item for item in proposed if item.reference.item_id in old_ids]
    findings = []
    for item in proposed:
        if item.reference.item_id in old_ids:
            continue
        for other in candidates:
            if item.kind is not other.kind:
                continue
            reason = _reason(item, other, threshold)
            if reason is None:
                continue
            message, level = reason
            findings.append(
                ConflictFinding(
                    level=level,
                    kind=FindingKind.POSSIBLE_DUPLICATE,
                    item=FindingItem(item.kind, item.reference.item_id, item.name, item.reference),
                    term=None,
                    term_change_kinds=(),
                    renamed_to=None,
                    via=other.reference,
                    check_id=None,
                    message=message,
                )
            )
        candidates.append(item)
    return tuple(findings)


def _reason(
    item: DiscoverableItem, other: DiscoverableItem, threshold: float
) -> tuple[str, ConflictLevel] | None:
    if item.content_digest == other.content_digest:
        return f"identical to {other.name}", ConflictLevel.CHECK
    if item.executable_digest is not None and item.executable_digest == other.executable_digest:
        return f"same script or normalised prompt as {other.name}", ConflictLevel.CHECK
    score = max(similarity(item.name, other.name), similarity(item.description, other.description))
    if score > 0 and score >= threshold:
        return f"similar to {other.name}, consider reusing or extending it", ConflictLevel.INFO
    return None
