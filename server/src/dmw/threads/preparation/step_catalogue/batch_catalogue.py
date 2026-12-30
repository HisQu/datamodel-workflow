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
RUN_PLAN_UNITS: Final = BuiltinToolRef(name="run_plan_units", version=1)
RUN_PLAN_UNITS_WORKFLOW: Final = "workflow"
"""The input naming the exact Workflow version each unit runs as a sub-Run: a pinned item,
so the definition's references read it (ADR-0032 D8)."""
RUN_PLAN_UNITS_PLAN: Final = "plan"
RUN_PLAN_UNITS_INTENT: Final = "intent"
"""The optional input every unit's Run starts with as its Workflow input of that name (R4)."""
SUB_RUN_TOOLS: Final = frozenset({RUN_PLAN_UNITS})
"""Built-in tools that run units as sub-Runs on the Run's connector with its LLM: the server
runs the step, but the Run needs both (`run_needs`)."""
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
    declarations["maximum_vitae"] = _PARAMETER.validate_python(
        {
            "type": "integer",
            "minimum": 0,
            "default": 0,
            "description": "The most vitae one plan takes; 0 for no cap.",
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
                    description=(
                        "Final output refs labelled with unit ids: this Thread's, or the "
                        "unit sub-Runs of this Run's batch for the plan."
                    ),
                ),
            }
        ),
        parameters=MappingProxyType(
            {
                "vita": _PARAMETER.validate_python(
                    {
                        "type": "string",
                        "default": "",
                        "description": (
                            "Document version selected in the plan; empty for the plan's "
                            "only plannable vita."
                        ),
                    }
                )
            }
        ),
        outputs=MappingProxyType({"assembly": ValueKind.ITEM, "abox": ValueKind.INSTANCE_DATA}),
        model_use=ModelUse.NONE,
        limits=None,
    ),
    RUN_PLAN_UNITS: ToolInterface(
        inputs=MappingProxyType(
            {
                RUN_PLAN_UNITS_PLAN: ToolInput(
                    accepts=(ValueKind.ITEM,),
                    required=True,
                    description="The plan as a review step of this Run confirmed it.",
                ),
                RUN_PLAN_UNITS_WORKFLOW: ToolInput(
                    accepts=(ValueKind.ITEM,),
                    required=True,
                    description="The exact Workflow each unit runs, as a pinned item.",
                ),
                RUN_PLAN_UNITS_INTENT: ToolInput(
                    accepts=(ValueKind.TEXT,),
                    required=False,
                    description="The research intent each unit's Run starts with.",
                ),
            }
        ),
        parameters=MappingProxyType({}),
        outputs=MappingProxyType({"units": ValueKind.ITEM_REFS, "run": ValueKind.ITEM}),
        model_use=ModelUse.NONE,
        limits=None,
    ),
}
BATCH_DESCRIPTIONS: Final = {
    PLAN_BATCHES: "Plan extraction units from frozen source vitae without calling an LLM.",
    ASSEMBLE_VITA: "Assemble a vita manifest from final checked Thread outputs.",
    RUN_PLAN_UNITS: "Run each unit of a reviewed plan as a sub-Run, then list their outputs.",
}
