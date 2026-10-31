"""What an "Edit an item" Thread edits, as its edit step's `item` input names it (ADR-0031 D2):
an item at its exact version, `<item>@<version>`, followed by ` within <Workflow>@<version>`
when it is changed as that Workflow version runs it, so a version the project doesn't hold is
derived within it (ADR-0037 D7); or one term of an ontology module version,
`<module>@<version>#<term IRI>`. The input is text, which the agent in the Thread reads as it is.

This is the one grammar of that text. The web app reads it by the same rules
(`frontend/src/features/threads/prepare/author/editedItem.ts`), and both sides' tests read the
cases of `schema/edited-items/golden.json`, so neither changes it alone. Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

_WITHIN: Final = " within "
_TERM: Final = "#"
_IRI: Final = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:\S+$")
"""A term's IRI is absolute, so it has a scheme."""


@dataclass(frozen=True, slots=True)
class EditedItem:
    item: VersionRef
    """The item version edited, or the module version a term's edits go into."""
    within: VersionRef | None = None
    """The Workflow version the item is changed in, as it runs it."""
    term: str | None = None
    """The term's IRI, for a term's edit."""


def parse_edited_item(text: str) -> EditedItem | None:
    """The edited item the text names; `None` for text that names none."""
    parts = text.split(_WITHIN)
    if len(parts) > 1:
        versions = [_version(part) for part in parts]
        if len(versions) != 2 or versions[0] is None or versions[1] is None:
            return None
        return EditedItem(versions[0], within=versions[1])
    reference, separator, term = text.partition(_TERM)
    item = _version(reference)
    if item is None:
        return None
    if not separator:
        return EditedItem(item)
    return EditedItem(item, term=term) if _IRI.fullmatch(term) else None


def _version(text: str) -> VersionRef | None:
    try:
        return VersionRef.parse(text)
    except DmwError:
        return None
