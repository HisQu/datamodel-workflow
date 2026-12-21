"""The credential generation in stored users: which accounts are still at one, and the
update that starts the next. Shared by every write that sets a credential."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts.domain.users import INITIAL_CREDENTIAL_GENERATION

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document


def at_generation(generation: int) -> Document:
    """The filter for an account still at credential `generation`. Records written before
    generations existed have none: they are at the initial one."""
    if generation == INITIAL_CREDENTIAL_GENERATION:
        return {"credential_generation": {"$in": [INITIAL_CREDENTIAL_GENERATION, None]}}
    return {"credential_generation": generation}


def next_generation() -> Document:
    """The update that starts the next credential generation."""
    return {"$inc": {"credential_generation": 1}}
