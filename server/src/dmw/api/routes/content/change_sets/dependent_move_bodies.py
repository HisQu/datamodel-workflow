"""Body of "Move dependents" (#282): the items of a change set's head that still pin an older
version of what it changes, and the edits that move them, which a reviewer commits through the
change set's ordinary commit on the same head (each move as `item_move_bodies` gives it)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.project_content.item_move_bodies import DependentMoveBody
from dmw.content.public.project import ReplaceItemBody

if TYPE_CHECKING:
    from dmw.content.public.services import DependentMoves


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DependentMovesBody(_Body):
    head: str = Field(description="The head the moves were read on; commit the edits on it.")
    moves: list[DependentMoveBody] = Field(
        description="Each item that gets a new version, by item ID; empty if nothing pins an "
        "older version of what the change set changes."
    )
    edits: list[ReplaceItemBody] = Field(
        description="The edits that make the moves, for `POST …/commits` on `head`."
    )

    @classmethod
    def of(cls, planned: DependentMoves) -> Self:
        return cls(
            head=str(planned.head),
            moves=[DependentMoveBody.of(move) for move in planned.moves],
            edits=[
                ReplaceItemBody(
                    operation="replace",
                    item_id=str(edit.item_id),
                    content=edit.content,
                    based_on=None if edit.based_on is None else str(edit.based_on),
                )
                for edit in planned.edits
            ],
        )
