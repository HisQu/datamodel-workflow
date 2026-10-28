"""The built-in tool `select_ontology_slice@1` (content D-19): the small part of the bound
model an entry needs, from its text, its reviewed annotations and its similar examples.
Method adapted from haiu (HisQu AI Utilities) by Martin Kuric, MIT licence (CO-13)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind

SELECT_ONTOLOGY_SLICE: Final = BuiltinToolRef(name="select_ontology_slice", version=1)
TEXT_INPUT: Final = "text"
EXPANDED_INPUT: Final = "expanded"
ANNOTATIONS_INPUT: Final = "annotations"
EXAMPLES_INPUT: Final = "examples"
SLICE_OUTPUT: Final = "slice"
TERMS_OUTPUT: Final = "terms"
"""The slice's terms as cards, by IRI: what the Data model view browses as the slice (F95)."""

ONTOLOGY_SLICE_TOOLS: Final = MappingProxyType(
    {
        SELECT_ONTOLOGY_SLICE: ToolInterface(
            inputs=MappingProxyType(
                {
                    TEXT_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT_UNITS,),
                        required=True,
                        description="The entry's text, as the source writes it, by segment.",
                    ),
                    EXPANDED_INPUT: ToolInput(
                        accepts=(ValueKind.TEXT_UNITS,),
                        required=False,
                        description="The entry with its abbreviations written out.",
                    ),
                    ANNOTATIONS_INPUT: ToolInput(
                        accepts=(ValueKind.ANNOTATIONS,),
                        required=False,
                        description=(
                            "The reviewed annotations: each label's terms anchor the slice, "
                            "and each quote is matched inside its label's terms."
                        ),
                    ),
                    EXAMPLES_INPUT: ToolInput(
                        accepts=(ValueKind.ITEM_REFS,),
                        required=False,
                        description=(
                            "Similar accepted examples: a term half of them use is an anchor."
                        ),
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType(
                {SLICE_OUTPUT: ValueKind.TEXT, TERMS_OUTPUT: ValueKind.TERM_CARDS}
            ),
            model_use=ModelUse.NONE,
            limits=None,
        )
    }
)

ONTOLOGY_SLICE_DESCRIPTIONS: Final = MappingProxyType(
    {
        SELECT_ONTOLOGY_SLICE: "Select the part of the bound model an entry needs: the terms "
        "its words, trigger forms, reviewed annotations and similar examples name, their "
        "parents and the properties around them, each with why (content D-19). A first "
        "search through the ontology that keeps the context small.",
    }
)
