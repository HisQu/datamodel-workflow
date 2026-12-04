"""The built-in tool `propose_upstream_change@1` (M6, the ontology loop; built provisionally
2026-12-03): its interface, permission and call-line status. It runs in
`upstream_proposal_effects.py`."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind
from dmw.threads.ports import RunPermission

PROPOSE_UPSTREAM_CHANGE: Final = BuiltinToolRef(name="propose_upstream_change", version=1)
PROPOSED_CHANGE_SET_INPUT: Final = "change_set"
PULL_REQUEST_OUTPUT: Final = "pull_request"

NOTHING_UPSTREAM: Final = "Nothing to propose upstream"
"""Starts the text when the change set changes no pinned module's file."""
MOVED_MARK: Final = "**Moved since import**"
"""Starts the text when the followed branch changed a target file since the import."""
ALREADY_OPEN_MARK: Final = "Already open:"
BASE_REWRITTEN_MARK: Final = "**Base rewritten**"
"""Starts the text when the base branch lost the imported commit while the draft opened."""


def upstream_proposal_status(text: str) -> str:
    """The step's outcome for its call line."""
    if text.startswith(NOTHING_UPSTREAM):
        return "nothing upstream"
    if text.startswith(BASE_REWRITTEN_MARK):
        return "base rewritten"
    if text.startswith(MOVED_MARK):
        return "moved since import"
    if text.startswith(ALREADY_OPEN_MARK):
        return "already open"
    return "draft opened"


UPSTREAM_PROPOSAL_TOOLS: Final = MappingProxyType(
    {
        PROPOSE_UPSTREAM_CHANGE: ToolInterface(
            inputs=MappingProxyType(
                {
                    PROPOSED_CHANGE_SET_INPUT: ToolInput(
                        accepts=(ValueKind.CHANGE_SET,),
                        required=True,
                        description=(
                            "The change set a curator asked to merge in the review step "
                            "before: its changes to pinned modules go upstream."
                        ),
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({PULL_REQUEST_OUTPUT: ValueKind.TEXT}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
    }
)

UPSTREAM_PROPOSAL_PERMISSIONS: Final = MappingProxyType(
    {PROPOSE_UPSTREAM_CHANGE: RunPermission.MAKE_RELEASE}
)

UPSTREAM_PROPOSAL_DESCRIPTIONS: Final = MappingProxyType(
    {
        PROPOSE_UPSTREAM_CHANGE: "Propose the reviewed change to the pinned modules' upstream "
        "repository as a draft pull request: only the changed statements of each file, cut "
        "from the commit the modules were imported from, naming the Run, the change set and "
        "its competency questions.",
    }
)
