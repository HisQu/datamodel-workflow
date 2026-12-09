"""The items that make ingestion a process (processes.md P-2, P-7; Q-30, Q-81), offline:
Python tools with their pinned environment, `workspace_file` values and the human step that
asks for one, and tool steps that propose a corpus import into the Thread's corpus."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.definition_rules import definition_problems
from dmw.content.process.steps import HumanStepDefinition, StepContent
from dmw.content.process.tools import ToolRuntime, parse_tool, serialise_tool
from dmw.content.process.value_kinds import ValueKind, described_file, value_problems
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from tests.content.process.item_checks import support

if TYPE_CHECKING:
    from pydantic import JsonValue

PYTHON_TOOL: Final = """# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb4"
# name = "convert_fictional_register"
# description = "Convert a fictional register file into corpus documents."
# runtime = "python"
# model_use = "none"
#
# [inputs.source]
# accepts = ["workspace_file"]
# required = true
#
# [outputs.corpus]
# kind = "corpus_import"
#
# [limits]
# timeout_seconds = 600
# memory_megabytes = 512
# output_megabytes = 64
# ///
# /// script
# requires-python = "==3.13.*"
# dependencies = ["dmw-fictional-converter==1.0.0", "pdfplumber==0.11.10"]
#
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///
from dmw_tool_sdk import read_request, write_result
"""


def _problems_of(text: str) -> str:
    with pytest.raises(DmwError) as raised:
        parse_tool(text.encode())
    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
    return compact_json_text(dict(raised.value.details))


def test_a_python_tool_round_trips_with_its_pinned_environment() -> None:
    stored = parse_tool(PYTHON_TOOL.encode())
    tool = stored.content

    assert tool.runtime is ToolRuntime.PYTHON
    assert tool.file_suffix == ".py"
    environment = tool.python_environment()
    assert environment is not None
    assert environment.dependencies == ("dmw-fictional-converter==1.0.0", "pdfplumber==0.11.10")
    assert environment.exclude_newer == "2026-10-01T00:00:00Z"
    assert serialise_tool(stored.item_id, tool) == PYTHON_TOOL.encode()


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (("pdfplumber==0.11.10", "pdfplumber>=0.11"), "not pinned"),
        (('# exclude-newer = "2026-10-01T00:00:00Z"\n', ""), "exclude-newer"),
        (('# requires-python = "==3.13.*"\n', ""), "requires-python"),
        (("# /// script", "# /// not-a-script"), "script"),
        (('# runtime = "python"', '# runtime = "node"'), "runtime must be 'python'"),
    ],
)
def test_a_python_tool_without_a_reproducible_environment_is_refused(
    change: tuple[str, str], problem: str
) -> None:
    assert problem in _problems_of(PYTHON_TOOL.replace(*change))


@pytest.mark.parametrize(
    ("path", "valid"),
    [
        ("reports/bayer-2025-de.pdf", True),
        ("bericht ä.pdf", True),
        ("../outside.pdf", False),
        ("/absolute.pdf", False),
        ("C:/drive.pdf", False),
        ("reports//double.pdf", False),
        ("reports/./here.pdf", False),
        ("back\\slash.pdf", False),
        ("trailing/", False),
    ],
)
def test_a_workspace_path_is_relative_and_stays_inside(path: str, *, valid: bool) -> None:
    assert (value_problems(ValueKind.WORKSPACE_FILE, {"path": path}) == ()) is valid


@pytest.mark.parametrize(
    ("metadata", "valid"),
    [
        ({"global maximum": "4095", "center": "UChicago"}, True),
        ({}, True),
        ({"": "4095"}, False),
        ({"center": ""}, False),
        ({"center": 4095}, False),
    ],
)
def test_a_workspace_file_carries_key_value_metadata(metadata: JsonValue, *, valid: bool) -> None:
    """processes.md, File metadata: string keys to string values, neither empty."""
    value: JsonValue = {"path": "anatomy1.hdr", "metadata": metadata}
    assert (value_problems(ValueKind.WORKSPACE_FILE, value) == ()) is valid


def test_a_step_output_with_an_input_path_describes_that_input() -> None:
    """processes.md, File metadata: what a step read out of a file it was given is about
    that file; an output of any other path is about itself."""
    inputs = {"anatomy1.hdr": "input header", "anatomy1.img": "input image"}
    assert described_file("anatomy1.hdr", inputs, "output") == "input header"
    assert described_file("atlas.hdr", inputs, "output") == "output"


def test_a_human_step_asking_for_a_workspace_file_makes_a_workspace_file_part() -> None:
    step = support.step(
        {
            "kind": "human",
            "name": "Choose the register",
            "description": "",
            "instructions": "Name the file.",
            "inputs": {},
            "response": {"kind": "workspace_file", "suffixes": [".pdf"]},
        }
    )

    assert isinstance(step.definition, HumanStepDefinition)
    assert step.definition.output_part_kinds() == {
        "comment": frozenset({ValueKind.TEXT}),
        "result": frozenset({ValueKind.WORKSPACE_FILE}),
    }


def _import_step(propose: JsonValue, tool: str) -> StepContent:
    return support.step(
        support.tool_step(
            tool=tool,
            inputs={"source": {"source": "input", "input": "source"}},
            input_slots={"source": {"accepts": ["workspace_file"], "required": True}},
            propose=propose,
        )
    )


def _paths(step: StepContent, repository: support.Repository) -> set[str]:
    return {problem.path for problem in definition_problems(step, "content", repository.context())}


def test_a_corpus_import_is_proposed_into_the_bound_corpus_and_nowhere_else() -> None:
    repository = support.Repository()
    tool = str(repository.add(support.reference(20), parse_tool(PYTHON_TOOL.encode()).content))
    into_corpus: JsonValue = {
        "output": "corpus",
        "as": {"kind": "corpus", "corpus": "bound", "mode": "upsert"},
        "title": "Import a register",
    }
    as_artifact: JsonValue = {
        "output": "corpus",
        "as": {"kind": "artifact", "item": "new", "name": "Register"},
        "title": "Import a register",
    }

    assert _paths(_import_step(into_corpus, tool), repository) == set()
    assert "content.definition.propose" in _paths(_import_step(None, tool), repository)
    assert "content.definition.propose.as.kind" in _paths(
        _import_step(as_artifact, tool), repository
    )
