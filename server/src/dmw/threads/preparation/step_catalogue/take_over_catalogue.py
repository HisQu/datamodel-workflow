"""The built-in tool `take_over_versions@1` (his 19 Dec 12:20 word, "runs also started on the
items we want to take over"; built provisionally, awaiting acceptance): the pins around one
item moved to the versions the Run's model version holds, by module B's one planner
(`pin_moves.taken_over`), and proposed as one change set for review, which the tool opens
itself (`opens_change_set`)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind

TAKE_OVER_VERSIONS: Final = BuiltinToolRef(name="take_over_versions", version=1)
ITEM_INPUT: Final = "item"
TAKEN_OVER_CHANGE_SET: Final = "change_set"

TAKE_OVER_TOOLS: Final = MappingProxyType(
    {
        TAKE_OVER_VERSIONS: ToolInterface(
            inputs=MappingProxyType(
                {
                    ITEM_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT,),
                        required=True,
                        description="The item whose versions to take over: its ID, or any of its "
                        "versions (`<item id>@<version>`); the pins move to the versions the "
                        "Run's model version holds, whichever version is named.",
                    )
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({TAKEN_OVER_CHANGE_SET: ValueKind.CHANGE_SET}),
            model_use=ModelUse.NONE,
            limits=None,
            opens_change_set=True,
        )
    }
)

TAKE_OVER_DESCRIPTIONS: Final = MappingProxyType(
    {
        TAKE_OVER_VERSIONS: "Move the pins around one item to the versions the project holds: "
        "the item's own pins to older versions of other items, and every pin to an older "
        "version of the item, with the items that pin those, proposed as one change set.",
    }
)
