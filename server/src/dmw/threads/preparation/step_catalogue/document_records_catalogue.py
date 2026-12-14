"""The built-in tool `import_document_records@1` (content D-7, D-18; built provisionally, the
orchestrator, 3 Dec): the one document records file of the bound source version, read by the
server and handed on as the step's corpus import, which the step proposes for curator review."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind

IMPORT_DOCUMENT_RECORDS: Final = BuiltinToolRef(name="import_document_records", version=1)
RECORDS_INPUT: Final = "documents"
IMPORT_OUTPUT: Final = "corpus"

DOCUMENT_RECORDS_TOOLS: Final = MappingProxyType(
    {
        IMPORT_DOCUMENT_RECORDS: ToolInterface(
            inputs=MappingProxyType(
                {
                    RECORDS_INPUT: ToolInput(
                        accepts=(ValueKind.SOURCE_VERSION,),
                        required=True,
                        description="The uploaded source version, holding one document "
                        "records file (.jsonl or .ndjson).",
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({IMPORT_OUTPUT: ValueKind.CORPUS_IMPORT}),
            model_use=ModelUse.NONE,
            limits=None,
        )
    }
)

DOCUMENT_RECORDS_DESCRIPTIONS: Final = MappingProxyType(
    {
        IMPORT_DOCUMENT_RECORDS: "Read the one document records file of the bound source "
        "version, check it as every corpus import is checked, and hand its documents on as "
        "they are, for the step to propose as an import into the Thread's corpus.",
    }
)
