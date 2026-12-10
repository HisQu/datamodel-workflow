"""The built-in tool `import_upstream_modules@1` (open work E3, built provisionally
2026-11-26): a newer upstream version of the project's pinned ontology modules, read by the
server without a clone and proposed as one change set for review, which the tool opens
itself (`opens_change_set`)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind
from dmw.content.public.reviews import ADDED_INPUT, RETIRED_INPUT, version_reference

IMPORT_UPSTREAM_MODULES: Final = BuiltinToolRef(name="import_upstream_modules", version=1)
VERSION_INPUT: Final = "version"
FOLDER_INPUT: Final = "folder"
IMPORTED_CHANGE_SET: Final = "change_set"

UPSTREAM_IMPORT_TOOLS: Final = MappingProxyType(
    {
        IMPORT_UPSTREAM_MODULES: ToolInterface(
            inputs=MappingProxyType(
                {
                    VERSION_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT,),
                        required=False,
                        description=(
                            "A repository link in any usual form (https or ssh, with or "
                            "without .git, a branch, tag or commit link), or a branch, tag "
                            "or commit; empty: the branch or tag the pins follow."
                        ),
                    ),
                    FOLDER_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT,),
                        required=False,
                        description=(
                            "An Agent Skills folder in that repository (holding SKILL.md) to "
                            "adopt as a skill with its references, pinned so the import "
                            "follows them; empty: import the pinned files."
                        ),
                    ),
                    ADDED_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT,),
                        required=False,
                        description=(
                            "Files of that version to pin as new items, one per line: "
                            "'<path> as <kind>', a kind one of module, shapes, rule, guide or "
                            "example; an example names the corpus entry that is its input: "
                            "'<path> as example for <entry key>'."
                        ),
                    ),
                    RETIRED_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT,),
                        required=False,
                        description=(
                            "Items the new files replace, one ID per line: few-shot examples, "
                            "modules, shapes or rules, removed with their pins in the same "
                            "change set; their versions stay in the history."
                        ),
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({IMPORTED_CHANGE_SET: ValueKind.CHANGE_SET}),
            model_use=ModelUse.NONE,
            limits=None,
            opens_change_set=True,
        )
    }
)

UPSTREAM_IMPORT_DESCRIPTIONS: Final = MappingProxyType(
    {
        IMPORT_UPSTREAM_MODULES: "Read the project's pinned ontology files at the version "
        "named, straight from their repository, and propose the items whose file changed, "
        "with the pins moved to that version, the files named to pin as new items and the "
        "items named to retire, as one change set; or adopt a skill folder of that "
        "repository as a pinned skill.",
    }
)

UPSTREAM_IMPORT_START_READERS: Final = MappingProxyType(
    {(IMPORT_UPSTREAM_MODULES, VERSION_INPUT): version_reference}
)
"""The version line is read by module B's one reader before a Run's start stores it: a line
it refuses, such as an address with a credential, never reaches the Thread's log."""
