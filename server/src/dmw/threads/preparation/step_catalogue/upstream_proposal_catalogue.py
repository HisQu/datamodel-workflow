"""The built-in tool `propose_upstream_change@1` (M6, the ontology loop; Johannes, 3 Dec:
"Draft PR now"; built provisionally 2026-12-03, awaiting Johannes): the change set a curator
asked to merge in the review step before it, proposed to the upstream repository of the
pinned modules it changes, as a draft pull request. Module B prepares the files from the
commit the modules were imported from, module A's GitHub App writes them; the tool runs it
as that curator, who must also hold `make_release` (reused, built provisionally, awaiting
Johannes's acceptance: an outward write in the project's name)."""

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


def upstream_proposal_status(text: str) -> str:
    """The step's outcome for its call line."""
    if text.startswith(NOTHING_UPSTREAM):
        return "nothing upstream"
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
