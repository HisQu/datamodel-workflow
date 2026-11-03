"""The built-in tool `publish_derived_records@1`: mark a corpus version's derived records
complete once every document has one (content `derived_records`; workflow design 0.4,
"Embed the corpus", step `publish`). It reads no record: module B counts which documents
of the Thread's bound corpus version have a record of the given identity."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind

PUBLISH_DERIVED_RECORDS: Final = BuiltinToolRef(name="publish_derived_records", version=1)
RECORDS_INPUT: Final = "records"
PUBLICATION_OUTPUT: Final = "publication"
COMPLETE_PREFIX: Final = "Complete:"
INCOMPLETE_PREFIX: Final = "Not complete:"

DERIVED_RECORDS_TOOLS: Final = MappingProxyType(
    {
        PUBLISH_DERIVED_RECORDS: ToolInterface(
            inputs=MappingProxyType(
                {
                    RECORDS_INPUT: ToolInput(
                        accepts=(ValueKind.DERIVED_RECORDS,),
                        required=True,
                        description=(
                            "Records a step before made: their kind and identity name the "
                            "set to publish."
                        ),
                    )
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({PUBLICATION_OUTPUT: ValueKind.TEXT}),
            model_use=ModelUse.NONE,
            limits=None,
        )
    }
)

DERIVED_RECORDS_DESCRIPTIONS: Final = MappingProxyType(
    {
        PUBLISH_DERIVED_RECORDS: "Mark the records of the bound corpus version complete, "
        "if every document has one of the same kind and identity; otherwise say how many "
        "documents still lack one. Later Runs read only complete sets.",
    }
)


def publication_sentence(document_count: int, missing_count: int) -> str:
    """What the step says it did: complete, or how many documents are left."""
    if missing_count == 0:
        return (
            f"{COMPLETE_PREFIX} all {document_count} documents of this corpus version have "
            "their records. Later Runs read them."
        )
    return (
        f"{INCOMPLETE_PREFIX} {missing_count} of {document_count} documents of this corpus "
        "version have no records yet. Start this Workflow again to add them."
    )


def derived_records_publication_status(text: str) -> str:
    """The status a publication sentence reports, for its call line."""
    return "published" if text.startswith(COMPLETE_PREFIX) else "incomplete"
