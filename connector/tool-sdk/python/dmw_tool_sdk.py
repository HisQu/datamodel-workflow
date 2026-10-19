"""dmw_tool_sdk: the module a DMW Python tool imports to talk to the connector (processes.md
P-2, P-6). The connector copies it into every run folder, next to the tool, and speaks
dmw-tool-io/1 with it: the request in request.json, the result in out/result.json.

    from dmw_tool_sdk import read_request, write_result
    request = read_request()
    write_result({"expanded": expand(request["inputs"]["units"])})

Inputs come as values. A `workspace_file` input is a file the PC owner's workspace holds;
the connector copied it into the run folder and hashed it: `input_file(name)` is its path.
Outputs too large for a value (a corpus import) are files under `output_folder(name)`,
named in the result by `file_reference(path)`; the connector uploads them.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Final

sdk_version: Final = "dmw-tool-sdk/1"
IO_FORMAT: Final = "dmw-tool-io/1"

_run_folder_text = os.environ.get("DMW_RUN_FOLDER")
if not _run_folder_text:
    message = "DMW_RUN_FOLDER is not set: a DMW tool runs only inside the DMW connector."
    raise RuntimeError(message)
RUN_FOLDER: Final = Path(_run_folder_text)
OUTPUT_DIRECTORY: Final = RUN_FOLDER / "out"
INPUT_DIRECTORY: Final = RUN_FOLDER / "inputs"


def read_request() -> dict[str, Any]:
    """The run's request: the tool's name and VersionRef, its parameters (declared
    defaults already applied by the server), its inputs by name, as values, and the
    workspace (`None` unless the PC owner let tools use a folder of theirs)."""
    request = json.loads((RUN_FOLDER / "request.json").read_text(encoding="utf-8"))
    if request.get("format") != IO_FORMAT:
        message = f"The request is not {IO_FORMAT}."
        raise ValueError(message)
    return {
        "tool": request["tool"],
        "parameters": request["parameters"],
        "inputs": {name: entry["value"] for name, entry in request["inputs"].items()},
        "workspace": request["workspace"],
    }


def write_result(outputs: dict[str, Any]) -> None:
    """Hand the outputs back, by output name. Call it once, at the end; the connector reads
    it after the tool exits with code 0."""
    result = json.dumps({"format": IO_FORMAT, "outputs": outputs}, ensure_ascii=False)
    (OUTPUT_DIRECTORY / "result.json").write_text(result, encoding="utf-8")


def input_folder(name: str) -> Path:
    """The folder the connector put input `name`'s files in."""
    return INPUT_DIRECTORY / _checked_name(name)


def input_file(name: str) -> Path:
    """The copy of a `workspace_file` input in the run folder."""
    value = read_request()["inputs"][name]
    return Path(value["file"])


def output_folder(name: str) -> Path:
    """A folder under out/ for output `name`'s files, created on first use."""
    folder = OUTPUT_DIRECTORY / _checked_name(name)
    folder.mkdir(exist_ok=True)
    return folder


def file_reference(path: Path) -> dict[str, str]:
    """`{"file": …}` for a file under out/, as an uploaded output's value names it."""
    relative = path.resolve().relative_to(OUTPUT_DIRECTORY.resolve())
    return {"file": relative.as_posix()}


def _checked_name(name: str) -> str:
    if not name or not all(character.islower() or character.isdigit() or character == "_" for character in name):
        message = f"{name!r} is not an input or output name."
        raise ValueError(message)
    return name
