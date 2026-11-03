"""`request.json` for a tool run, `dmw-tool-request/2`: written here, read by the SDK in `sdk/`,
which this module's version of the server sends with it. The connector writes the bytes into
the run folder and never reads them.

    {"format": "dmw-tool-request/2",
     "tool": {"name": ..., "ref": ...},
     "parameters": {...},
     "inputs": {<name>: {"value": <JSON>},
                <name>: {"value": <frozen input>, "files": true},
                <name>: {"value": {"path": ...}, "workspace_file": true}},
     "model": <model identity> | null}

An input is an inline value, a frozen input the connector stages as a file set, or a file the
connector copies from the PC owner's workspace.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import ValueKind
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Collection

    from pydantic import JsonValue

    from dmw.threads.domain.tool_turn_entries import ToolRunPlan

REQUEST_FORMAT: Final = "dmw-tool-request/2"


def workspace_file_inputs(run: ToolRunPlan) -> dict[str, str]:
    """The inputs the connector copies from the PC owner's workspace: input name to the path
    relative to the workspace."""
    files: dict[str, str] = {}
    for name, value in run.inputs.items():
        if value.kind is ValueKind.WORKSPACE_FILE and isinstance(value.value, dict):
            path = value.value.get("path")
            if isinstance(path, str):
                files[name] = path
    return files


def request_text(run: ToolRunPlan, *, file_set_inputs: Collection[str]) -> str:
    """The run's `request.json`. `file_set_inputs` are the inputs the connector stages as file
    sets; workspace files are the inputs of kind `workspace_file`."""
    workspace = workspace_file_inputs(run)
    inputs: dict[str, JsonValue] = {}
    for name, value in run.inputs.items():
        entry: dict[str, JsonValue] = {"value": value.value}
        if name in file_set_inputs:
            entry["files"] = True
        elif name in workspace:
            entry["workspace_file"] = True
        inputs[name] = entry
    document: dict[str, JsonValue] = {
        "format": REQUEST_FORMAT,
        "tool": {"name": run.tool_name, "ref": run.tool},
        "parameters": dict(run.parameters),
        "inputs": inputs,
        "model": None if run.model is None else run.model.model_dump(mode="json"),
    }
    return compact_json_text(document)
