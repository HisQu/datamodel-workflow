"""The one fixture of hit units and their contexts (#218, #104; `Segment.units`): a vita whose
head leads two regests, one with a sentence of its own, and a letter whose parts no head
leads. Both the search's units and the document read's contexts are checked against it.
Fictional text."""

from __future__ import annotations

from dmw.content.domain.documents import CorpusDocument, Segment
from dmw.kernel.ids import ItemId

VITA_TEXT = "Hugo Klammer, notary. 1. Asks for a seal. 2. Seal granted. Paid."
_HEAD = Segment("head", None, 0, 21, ())
_FIRST = Segment("subentry", 1, 22, 41, ())
_SENTENCE = Segment("sentence", 1, 60, 65, ())
_SECOND = Segment("subentry", 2, 42, 65, (_SENTENCE,))
VITA = CorpusDocument(
    ItemId.generate(),
    "vita-1",
    {},
    VITA_TEXT,
    Segment("entry", None, 0, len(VITA_TEXT), (_HEAD, _FIRST, _SECOND)),
)
LETTER_TEXT = "Part one. Part two."
LETTER = CorpusDocument(
    ItemId.generate(),
    "letter-1",
    {},
    LETTER_TEXT,
    Segment(
        "letter",
        None,
        0,
        len(LETTER_TEXT),
        (Segment("part", 1, 0, 9, ()), Segment("part", 2, 10, 19, ())),
    ),
)

UNIT_CONTEXTS: dict[str, dict[str, str | None]] = {
    # Each regest is led by the head; a regest's own sentence is a unit no head leads.
    "vita-1": {
        "subentry.1": "head",
        "subentry.2": "head",
        "subentry.2/sentence.1": None,
    },
    # Parts are units, but no part leads the others.
    "letter-1": {"part.1": None, "part.2": None},
}
"""Each document's units, by path, with the path of the segment that leads each, if any.
A segment not named here (the head, the document) is no unit."""
