"""A project's work board (J-XD4 A): its declared columns, each with the project's artifacts of
the board's item schema whose derived status it shows. Reading needs `read_project`; the
cards are read at the project's latest content version, as the library search reads.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.kernel.ids import ItemId, ProjectId

work_boards_router = APIRouter(tags=["work boards"])


class BoardCardBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reference: str = Field(description="The card's artifact version, `<item id>@<blob id>`.")
    name: str
    description: str | None


class BoardColumnBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: str = Field(description="The status key its cards have, such as `open`.")
    name: str
    cards: list[BoardCardBody]


class WorkBoardBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    content_version: str
    board: str = Field(
        description="The board version read at `content_version`, `<item id>@<blob id>`."
    )
    item_schema: str = Field(description="The artifact schema of its cards.")
    columns: list[BoardColumnBody] = Field(description="In the board's order.")


@work_boards_router.get(
    "/projects/{project_id}/content/work-boards/{item_id}",
    summary="A work board's columns with the project's cards, each by its derived status",
    responses=CONTENT_READ_RESPONSES,
)
async def read_work_board(project_id: str, item_id: str, caller: Caller) -> WorkBoardBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    version = await caller.content.project_content.latest_version(project)
    board_version, board, columns = await caller.content.process_discovery.work_board(
        version, ItemId.parse(item_id)
    )
    return WorkBoardBody(
        content_version=str(version),
        board=str(board_version),
        item_schema=board.item_schema,
        columns=[
            BoardColumnBody(
                status=shown.column.status,
                name=shown.column.name,
                cards=[
                    BoardCardBody(
                        reference=str(card.reference), name=card.name, description=card.description
                    )
                    for card in shown.cards
                ],
            )
            for shown in columns
        ],
    )
