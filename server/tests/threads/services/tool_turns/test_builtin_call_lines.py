"""Every catalogued built-in step owns a line, without web-specific tool cases."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ValueKind
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.builtin_call_lines import BUILTIN_CALL_LINES, builtin_call_line

if TYPE_CHECKING:
    from pydantic import JsonValue


def output(value: JsonValue, kind: ValueKind = ValueKind.ITEM) -> ToolValue:
    return ToolValue(kind=kind, value=value, digest=tool_value_digest(value))


def test_all_catalogued_builtins_declare_both_languages() -> None:
    assert set(BUILTIN_CALL_LINES) == {str(tool) for tool in BUILTIN_TOOLS}
    for declaration in BUILTIN_CALL_LINES.values():
        assert declaration.en
        assert declaration.de


@pytest.mark.parametrize("tool", BUILTIN_CALL_LINES)
def test_builtin_output_has_a_single_line_in_each_language(tool: str) -> None:
    outputs = {
        "report": output({"status": "pass"}, ValueKind.CHECK_REPORT),
        "plan": output({"content": {"content": {"units": ["fictional-unit"]}}}),
        "assembly": output({"content": {"content": {"complete": True}}}),
        "run": output({"content": {"content": {"units": ["fictional-unit"]}}}),
        "publication": output(
            "Release 2 stays in DMW: it was not asked to go to ResearchSpace.", ValueKind.TEXT
        ),
        "release": output(
            {"dataset_id": "fictional-dataset", "version": 2, "title": "Fictional"},
            ValueKind.RELEASE,
        ),
    }
    line = builtin_call_line(tool, outputs)
    assert line is not None
    for text in (line.en, line.de):
        assert "→" in text
        assert "{" not in text
        assert "\n" not in text
    if tool == "builtin:run_checks@1":
        assert line.de.endswith("→ bestanden")


@pytest.mark.parametrize("count", [0, 1, 12])
def test_plan_counts_are_pluralized(count: int) -> None:
    line = builtin_call_line(
        "builtin:plan_batches@1",
        {"plan": output({"content": {"content": {"units": ["unit"] * count}}})},
    )
    assert line is not None
    assert line.en.endswith(f"{count} {'unit' if count == 1 else 'units'}")
    assert line.de.endswith(f"{count} {'Einheit' if count == 1 else 'Einheiten'}")


@pytest.mark.parametrize("complete", [True, False])
def test_assembly_reports_completeness(*, complete: bool) -> None:
    line = builtin_call_line(
        "builtin:assemble_vita_abox@1",
        {"assembly": output({"content": {"content": {"complete": complete}}})},
    )
    assert line is not None
    assert line.en.endswith("completed" if complete else "incomplete")
    assert line.de.endswith("abgeschlossen" if complete else "unvollständig")


def test_unknown_and_incomplete_outputs_have_no_misleading_line() -> None:
    assert builtin_call_line("builtin:unknown@1", {}) is None
    assert builtin_call_line("builtin:run_checks@1", {}) is None
    assert builtin_call_line("builtin:plan_batches@1", {}) is None
    assert ToolTurnFinishedPayload.model_fields["summary"].default is None
