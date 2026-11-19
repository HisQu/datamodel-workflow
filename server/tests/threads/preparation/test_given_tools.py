"""Spec: W2-6. The turn note says what a given tool takes, as its header declares it, so the
agent can build a call `run_tool` accepts: each input's kinds and whether it is required,
each parameter's type, choices, bounds, pattern and default. Pure; fictional tools."""

from __future__ import annotations

from dmw.content.process.tool_parameters import EnumParameter, IntegerParameter
from dmw.content.process.tools import ToolInput, ToolInterface
from dmw.content.public.process import ModelUse, ToolParameter, ValueKind
from dmw.threads.preparation.given_tools import interface_text


def _interface(parameters: dict[str, ToolParameter]) -> ToolInterface:
    return ToolInterface(
        inputs={"units": ToolInput(accepts=(ValueKind.TEXT_UNITS,), required=True)},
        parameters=parameters,
        outputs={},
        model_use=ModelUse.NONE,
        limits=None,
    )


def _choices(*values: str) -> EnumParameter:
    return EnumParameter(type="enum", values=values)


def test_a_tool_note_names_each_inputs_kinds_and_each_parameters_constraints() -> None:
    text = interface_text(
        _interface(
            {
                "mode": EnumParameter(type="enum", values=("quick", "full"), default="quick"),
                "depth": IntegerParameter(type="integer", minimum=1, maximum=3),
            }
        )
    )

    assert text == (
        "inputs: units (text_units, required), parameters: depth (integer, at least 1, "
        'at most 3); mode (enum, one of "quick" | "full", default "quick")'
    )


def test_tools_whose_choices_differ_are_told_apart() -> None:
    quick = interface_text(_interface({"mode": _choices("quick", "full")}))
    safe = interface_text(_interface({"mode": _choices("safe", "strict")}))

    assert quick != safe
