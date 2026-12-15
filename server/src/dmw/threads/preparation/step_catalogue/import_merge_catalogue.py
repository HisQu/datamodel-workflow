"""The built-in tool `merge_corpus_import@1` (imports as Runs; the orchestrator, 14 Dec, after
Johannes's "it did not lead to ready to use documents and segmentation in the process schema
run ... pls fix it"): an import Run merges its own corpus change set when the person who
checked its findings answered `merge` and may merge it alone; otherwise it waits for a curator
on the Reviews page. "Improve the segmentation" also gives it the rules its Run proposed: they
are merged first, by the same answer, so the corpus never holds documents cut by rules the
project does not have (the orchestrator, 14 Dec)."""

from __future__ import annotations

from enum import StrEnum, unique
from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind

MERGE_CORPUS_IMPORT: Final = BuiltinToolRef(name="merge_corpus_import", version=1)
PROPOSED_IMPORT_INPUT: Final = "import"
FINDINGS_ANSWER_INPUT: Final = "answer"
PROPOSED_RULES_INPUT: Final = "rules"
IMPORT_MERGE_OUTPUT: Final = "merged"
MERGE_CHOICE: Final = "merge"
"""The findings step's option that merges; any other leaves the import as proposed."""


@unique
class ImportMergeOutcome(StrEnum):
    """What the step did, as its `merged` output says it."""

    MERGED = "merged"
    WAITING_FOR_CURATOR = "waiting_for_curator"
    """The person may not merge it alone, or its impact needs an acknowledgement: a curator
    merges it on the Reviews page, and the Run's goal reads that merge."""
    RULES_MERGED_IMPORT_WAITING = "rules_merged_import_waiting"
    """The rules are merged; the import's impact needs an acknowledgement, so a curator merges
    it on the Reviews page."""
    NOT_MERGED = "not_merged"
    """The person chose another option, such as converting again first."""


IMPORT_MERGE_TOOLS: Final = MappingProxyType(
    {
        MERGE_CORPUS_IMPORT: ToolInterface(
            inputs=MappingProxyType(
                {
                    PROPOSED_IMPORT_INPUT: ToolInput(
                        accepts=(ValueKind.CHANGE_SET,),
                        required=True,
                        description="The corpus change set the import proposed.",
                    ),
                    PROPOSED_RULES_INPUT: ToolInput(
                        accepts=(ValueKind.CHANGE_SET,),
                        required=False,
                        description="The project content change set of the rules the import was "
                        "cut by, if the Run proposed them: merged first, both or neither.",
                    ),
                    FINDINGS_ANSWER_INPUT: ToolInput(
                        accepts=(ValueKind.CHOICE,),
                        required=True,
                        description=f"The answer of the step that checks the import's findings: "
                        f"`{MERGE_CHOICE}` merges it; any other leaves it proposed.",
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({IMPORT_MERGE_OUTPUT: ValueKind.TEXT}),
            model_use=ModelUse.NONE,
            limits=None,
        )
    }
)

IMPORT_MERGE_DESCRIPTIONS: Final = MappingProxyType(
    {
        MERGE_CORPUS_IMPORT: "Merge the proposed corpus import as the person who answered "
        f"`{MERGE_CHOICE}` in the findings step, if they may merge it alone; otherwise leave it "
        "for a curator on the Reviews page.",
    }
)
