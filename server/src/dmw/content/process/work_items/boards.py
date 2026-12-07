"""A work board (J-XD4 A): an `artifact` of schema `dmw-work-board/1` (`application/json`) that
a project writes as its own content, an instance of the process ontology's `dmwp:WorkBoard`.
DMW defines what a board is; each project declares its boards, for example:

    {"item_schema": "dmw-modelling-issue/1",
     "columns": [{"status": "open", "name": "Open"}, {"status": "resolved", "name": "Resolved"}]}

A card is one of the project's artifacts of `item_schema`, in the column of the status B derives
from its payload (`work_item_status`). Nothing about a card is stored on the board: no column
membership, no rank. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Self

from pydantic import Field, JsonValue, model_validator

from dmw.content.process.definition_values import DefinitionModel, KeyName, OneLineText
from dmw.content.process.work_items.modelling_issues import (
    MODELLING_ISSUE_SCHEMA,
    ModellingIssue,
    ModellingIssueStatus,
    modelling_issue_status,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from dmw.kernel.refs import VersionRef

WORK_BOARD_SCHEMA: Final = "dmw-work-board/1"
MAXIMUM_BOARD_COLUMNS: Final = 20


@dataclass(frozen=True, slots=True)
class WorkItemSchema:
    """A schema whose artifacts a board may show: its statuses, and how one is derived."""

    statuses: tuple[str, ...]
    status_of: Callable[[JsonValue], str]


WORK_ITEM_SCHEMAS: Final[Mapping[str, WorkItemSchema]] = MappingProxyType(
    {
        MODELLING_ISSUE_SCHEMA: WorkItemSchema(
            statuses=tuple(ModellingIssueStatus),
            status_of=lambda content: modelling_issue_status(
                ModellingIssue.model_validate(content)
            ),
        ),
    }
)
"""The work item schemas DMW knows; a board names one of them."""


class BoardColumn(DefinitionModel):
    status: KeyName
    name: OneLineText


class WorkBoard(DefinitionModel):
    item_schema: str
    columns: tuple[BoardColumn, ...] = Field(min_length=1, max_length=MAXIMUM_BOARD_COLUMNS)
    """In the order the board shows them."""

    @model_validator(mode="after")
    def _columns_are_statuses_of_the_schema(self) -> Self:
        schema = WORK_ITEM_SCHEMAS.get(self.item_schema)
        if schema is None:
            message = f"'{self.item_schema}' is no work item schema: {', '.join(WORK_ITEM_SCHEMAS)}"
            raise ValueError(message)
        statuses = [column.status for column in self.columns]
        unknown = sorted(set(statuses) - set(schema.statuses))
        if unknown:
            message = f"no status of {self.item_schema}: {', '.join(unknown)}"
            raise ValueError(message)
        if len(set(statuses)) != len(statuses):
            message = "a status has two columns"
            raise ValueError(message)
        return self


def work_item_status(schema: str, content: JsonValue) -> str:
    """The status B derives from a work item's payload; the schema must be a work item schema."""
    return WORK_ITEM_SCHEMAS[schema].status_of(content)


@dataclass(frozen=True, slots=True)
class BoardCard:
    """One work item as a card: its exact version, its own words and its derived status."""

    reference: VersionRef
    name: str
    description: str | None
    status: str


@dataclass(frozen=True, slots=True)
class ShownColumn:
    column: BoardColumn
    cards: tuple[BoardCard, ...]
    """By name, then reference."""


def board_columns(board: WorkBoard, cards: Iterable[BoardCard]) -> tuple[ShownColumn, ...]:
    """The board's columns in its order, each with the cards of its status. A status the
    board gives no column is not shown."""
    ordered = sorted(cards, key=lambda card: (card.name.casefold(), str(card.reference)))
    return tuple(
        ShownColumn(column, tuple(card for card in ordered if card.status == column.status))
        for column in board.columns
    )
