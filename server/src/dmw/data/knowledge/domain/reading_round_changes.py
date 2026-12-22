"""The changes to a reading round (`reading_rounds.py`), each under the rule that allows it: a
named lead closes it; who holds the project's right to run reading rounds changes who takes part,
adds documents and deletes it. A document never leaves a round: every record names it by its
number there. One that nobody reads is out of the reading, and what was given on it stays."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.data.knowledge.domain.reading_rounds import (
    ROUND_STATE_MACHINE,
    ReadingRound,
    RoundDeletion,
    RoundEvent,
    RoundState,
    check_lead,
    check_open,
    invalid_round,
    round_not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from datetime import datetime

    from dmw.data.knowledge.domain.reading_rounds import RoundItem

type RoundRule = Callable[[ReadingRound], ReadingRound]
"""A change as a rule: the round it makes of the round as it is, or why it may not."""


def check_right(*, by_right: bool) -> None:
    """Changing who takes part and deleting are the right's (module A), not a named lead's."""
    if not by_right:
        raise DmwError(ErrorCode.PERMISSION_DENIED, "Only who may run reading rounds does this.")


def closed(reading_round: ReadingRound, person: str, at: datetime) -> ReadingRound:
    check_lead(reading_round, person)
    state = ROUND_STATE_MACHINE.apply(reading_round.state, RoundEvent.CLOSE)
    return reading_round.model_copy(update={"state": state, "closed_at": at})


ROUND_JUDGED: Final = "reading_round_judged"
"""The reason a round holding a verdict or a comment is not deleted: it is closed instead."""


def deleted(
    reading_round: ReadingRound, person: str, at: datetime, *, judged: bool, by_right: bool = False
) -> ReadingRound:
    """The round deleted, if it holds no verdict and no comment (the owner, 18 Dec: "Can we
    just completely delete the closed failed rounds"); judgements are never lost."""
    check_right(by_right=by_right)
    if judged:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The round holds verdicts or comments: close it instead.",
            details={"state_machine": ROUND_STATE_MACHINE.name, "reason": ROUND_JUDGED},
        )
    state = ROUND_STATE_MACHINE.apply(reading_round.state, RoundEvent.DELETE)
    return reading_round.model_copy(
        update={"state": state, "deleted": RoundDeletion(by=person, at=at)}
    )


def with_people(
    reading_round: ReadingRound,
    leads: Sequence[str],
    readers: Sequence[Sequence[str]],
    *,
    by_right: bool = False,
) -> ReadingRound:
    """The round with these leads and, by item in order, these readers, as who may run reading
    rounds sets them at any time while it exists: several or none of each, both at once
    (the owner, 19 Dec: "Its not useful to havearbitrary limitations forthese"). A rule broken
    is `invalid_value`, with why."""
    check_right(by_right=by_right)
    if reading_round.state is RoundState.DELETED:
        raise round_not_found(reading_round.round_id)
    if len(readers) != len(reading_round.items):
        # Named from the round as it was before a document was added.
        raise changed_meanwhile()
    items = [
        {**item.model_dump(), "readers": tuple(names)}
        for names, item in zip(readers, reading_round.items, strict=True)
    ]
    return _checked(reading_round, {"leads": tuple(leads), "items": items})


def with_documents(
    reading_round: ReadingRound, added: Sequence[RoundItem], *, by_right: bool = False
) -> ReadingRound:
    """The open round with these documents after the ones it has, whose numbers stay (PRV-184).
    A document it has with the same results is refused, also while nobody reads it."""
    check_right(by_right=by_right)
    check_open(reading_round)
    there = {_read(item) for item in reading_round.items}
    for item in added:
        if _read(item) in there:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "The round has this document with this result already.",
                details={"reason": "reading_document_in_round", "document": item.document},
            )
        there.add(_read(item))
    return _checked(reading_round, {"items": (*reading_round.items, *added)})


def _read(item: RoundItem) -> tuple[str, frozenset[str]]:
    """What a reader is shown: the document, and the results it is read by."""
    return item.document, frozenset(item.sources)


def _checked(reading_round: ReadingRound, changes: dict[str, object]) -> ReadingRound:
    try:
        return ReadingRound.model_validate({**reading_round.model_dump(), **changes})
    except ValidationError as refused:
        raise invalid_round(refused) from refused


def changed_meanwhile() -> DmwError:
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION, "The round changed meanwhile. Reload it and try again."
    )
