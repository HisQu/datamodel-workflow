"""Bodies of an item's pin moves (#282 and his 19 Dec 12:20 word): one item a move gives a new
version, read by a change set's "Move dependents", and what taking over the versions around an
item would move, for its page, whose Run proposes the edits itself."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.project import ProjectItemKind

if TYPE_CHECKING:
    from dmw.content.public.services import DependentMove, TakenOver


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DependentMoveBody(_Body):
    item_id: str
    kind: ProjectItemKind
    name: str
    moved_from: str = Field(description="The version the head or model version holds.")
    moved_to: str = Field(description="The version the move gives it.")

    @classmethod
    def of(cls, move: DependentMove) -> Self:
        return cls(
            item_id=str(move.moved_from.item_id),
            kind=move.kind,
            name=move.name,
            moved_from=str(move.moved_from),
            moved_to=str(move.moved_to),
        )


class ItemTakeOverBody(_Body):
    version: str = Field(description="Commit ID of the model version the moves were read at.")
    name: str = Field(description="The item's name.")
    moves: list[DependentMoveBody] = Field(
        description="Each item that taking over would give a new version, the item itself "
        "included; empty if it and what pins it already use the versions the project holds."
    )
    upstream: str | None = Field(
        description="The repository the project's upstream pins follow for the item's file, "
        "whose import Workflow takes its newer versions over; null if they name none."
    )

    @classmethod
    def of(cls, taken: TakenOver) -> Self:
        return cls(
            version=str(taken.moves.head),
            name=taken.name,
            moves=[DependentMoveBody.of(move) for move in taken.moves.moves],
            upstream=taken.upstream,
        )
