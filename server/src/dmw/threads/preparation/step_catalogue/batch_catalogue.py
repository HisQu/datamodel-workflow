"""Library-independent batch tool interfaces (W-14, P-17)."""

from types import MappingProxyType
from typing import Final

from pydantic import TypeAdapter

from dmw.content.public.process import (
    BatchParameters,
    BuiltinToolRef,
    ModelUse,
    ToolInput,
    ToolInterface,
    ToolParameter,
    ValueKind,
)

PLAN_BATCHES: Final = BuiltinToolRef(name="plan_batches", version=1)
ASSEMBLE_VITA: Final = BuiltinToolRef(name="assemble_vita_abox", version=1)
_PARAMETER = TypeAdapter(ToolParameter)


def _parameters() -> dict[str, ToolParameter]:
    defaults = BatchParameters().model_dump(mode="json")
    declarations: dict[str, ToolParameter] = {}
    for name, default in defaults.items():
        if name == "complexity_overrides":
            declarations[name] = _PARAMETER.validate_python(
                {
                    "type": "string",
                    "default": "{}",
                    "description": "JSON object of document references to complexity hints.",
                }
            )
        elif isinstance(default, str):
            declarations[name] = _PARAMETER.validate_python({"type": "string", "default": default})
        else:
            declarations[name] = _PARAMETER.validate_python(
                {
                    "type": "number" if name == "complexity" else "integer",
                    "minimum": 1 if name in {"complexity", "context_tokens", "batch_size"} else 0,
                    "default": default,
                }
            )
    return declarations


BATCH_TOOLS: Final = {
    PLAN_BATCHES: ToolInterface(
        inputs=MappingProxyType(
            {
                "units": ToolInput(
                    accepts=(ValueKind.TEXT_UNITS,),
                    required=True,
                    description="Frozen source_scope@1 selection of whole document versions.",
                )
            }
        ),
        parameters=MappingProxyType(_parameters()),
        outputs=MappingProxyType({"plan": ValueKind.ITEM}),
        model_use=ModelUse.NONE,
        limits=None,
    ),
    ASSEMBLE_VITA: ToolInterface(
        inputs=MappingProxyType(
            {
                "plan": ToolInput(
                    accepts=(ValueKind.ITEM,),
                    required=True,
                    description="Reviewed artifact item of schema dmw-batch-plan/1.",
                ),
                "outputs": ToolInput(
                    accepts=(ValueKind.ITEM_REFS,),
                    required=True,
                    description="Final checked same-Thread output refs, labelled with unit ids.",
                ),
            }
        ),
        parameters=MappingProxyType(
            {
                "vita": _PARAMETER.validate_python(
                    {
                        "type": "string",
                        "description": "Document version selected in the plan.",
                    }
                )
            }
        ),
        outputs=MappingProxyType({"assembly": ValueKind.ITEM}),
        model_use=ModelUse.NONE,
        limits=None,
    ),
}
BATCH_DESCRIPTIONS: Final = {
    PLAN_BATCHES: "Plan extraction units from frozen source vitae without calling an AI model.",
    ASSEMBLE_VITA: "Assemble a vita manifest from final checked Thread outputs.",
}
