"""How seeding reads a change set's review (reviews.md R-3): it never shows what blocks a
merge, so it asks without, and the server does not compare the head with its base for it."""

from __future__ import annotations

from typing import Final

WITHOUT_BLOCKS: Final = {"merge_blocks": "false"}


def review_path(change_set_id: str) -> str:
    return f"/content/change-sets/{change_set_id}/review"
