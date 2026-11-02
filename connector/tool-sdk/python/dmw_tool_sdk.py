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

A tool that reads another team's files from a git clone in the workspace pins them by
commit: `pinned_checkout(relative, commit)` is the clone, refused unless it is at that
commit, and `path_inside(root, relative, what)` resolves a path inside it.

Data a tool derives and keeps on the PC across runs (an index) goes into
`derived_data(digest)`, named by the digest its `derived` value records, so a later run
finds it again; `derived_work_folder(name)` keeps a tool's state between runs. Models
fetched at install time are read from `model_folder()`; a tool run has no network.
"""

from __future__ import annotations

import json
import os
import re
from functools import cache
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
_DIGEST: Final = re.compile(r"(?:sha256:)?(?P<hex>[0-9a-f]{64})")
_WORK_NAME: Final = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")
_COMMIT: Final = re.compile(r"[0-9a-f]{40}")


def read_request() -> dict[str, Any]:
    """The run's request: the tool's name and VersionRef, its parameters (declared
    defaults already applied by the server), its inputs by name, as values, and the
    workspace (`None` unless the PC owner let tools use a folder of theirs)."""
    request = _request_document()
    return {
        "tool": request["tool"],
        "parameters": request["parameters"],
        "inputs": {name: _local_input(entry["value"]) if entry.get("source_scope") is True else entry["value"] for name, entry in request["inputs"].items()},
        "workspace": request["workspace"],
    }


def iter_text_units(name: str):
    """Iterate inline or scoped text units, one body at a time, without network."""
    yield from read_request()["inputs"][name]


def scope_digest(name: str) -> str | None:
    """The frozen scope digest, or None for an inline input."""
    entry = _request_document()["inputs"][name]
    return entry["value"]["scope_digest"] if entry.get("source_scope") is True else None


def scope_of(name: str) -> dict[str, object] | None:
    """What the server froze for a scoped input: the source scope, or a descriptor such as
    frozen derived records' set and items; None for an inline input."""
    entry = _request_document()["inputs"][name]
    return entry["value"].get("scope") if entry.get("source_scope") is True else None


class _SourceUnits:
    def __init__(self, value: dict[str, Any]) -> None:
        self._value = value
        self.scope_digest = value["scope_digest"]

    def __len__(self) -> int:
        return self._value["unit_count"]

    def __iter__(self):
        with Path(self._value["manifest"]).open(encoding="utf-8") as manifest:
            while line := manifest.readline(16 * 1024 + 1):
                if len(line) > 16 * 1024 or not line.endswith("\n"):
                    raise ValueError("A source manifest line exceeds its bound or is incomplete.")
                unit = json.loads(line)
                with Path(unit["file"]).open(encoding="utf-8", newline="") as body:
                    text = body.read()
                yield {"unit": unit["unit"], "text": text, "text_sha256": unit["text_sha256"], "source_map": unit["source_map"]}


def _local_input(value: Any) -> Any:
    return _SourceUnits(value) if isinstance(value, dict) and value.get("format") == "dmw-local-source/1" else value


def write_result(outputs: dict[str, Any]) -> None:
    """Hand the outputs back, by output name. Call it once, at the end; the connector reads
    it after the tool exits with code 0."""
    result = json.dumps({"format": IO_FORMAT, "outputs": outputs}, ensure_ascii=False)
    (OUTPUT_DIRECTORY / "result.json").write_text(result, encoding="utf-8")


def report_progress(done: int, total: int) -> None:
    """How much of its work the tool has done, such as documents converted of all: the
    Thread's step shows it as a progress bar (F67). Cheap enough to call for every document;
    the connector reads the latest count about once a second."""
    file = RUN_FOLDER / "tmp" / "progress.json"
    following = file.with_name("progress.json.next")
    try:
        following.write_text(json.dumps({"done": done, "total": total}), encoding="utf-8")
        following.replace(file)
    except OSError:
        # Windows refuses the replace while the connector reads the count: progress is
        # lossy, so this count is skipped and the next one goes through.
        return


def input_folder(name: str) -> Path:
    """The folder the connector put input `name`'s files in."""
    return INPUT_DIRECTORY / _checked_name(name)


def input_file(name: str) -> Path:
    """The copy of a `workspace_file` input in the run folder."""
    value = read_request()["inputs"][name]
    return Path(value["file"])


def workspace_root() -> Path:
    """The folder the PC owner opened to tools; refused if they opened none."""
    workspace = _request_document()["workspace"]
    if not workspace:
        message = "A workspace must be opened to this tool by the permission profile."
        raise SystemExit(message)
    return Path(workspace["path"]).resolve(strict=True)


def path_inside(root: Path, relative: str, what: str) -> Path:
    """`relative` resolved inside `root`, links included; refused if it leads outside."""
    path = Path(relative)
    if not relative or path.is_absolute() or path.drive or path.root:
        message = f"The {what} must be a relative path."
        raise SystemExit(message)
    resolved = (root / path).resolve(strict=True)
    if not resolved.is_relative_to(root):
        message = f"The {what} resolves outside its folder."
        raise SystemExit(message)
    return resolved


def pinned_checkout(relative: str, commit: str) -> Path:
    """The git clone at `relative` in the workspace, refused unless its HEAD is `commit`."""
    if not _COMMIT.fullmatch(commit):
        message = "A pinned commit is a full 40-character commit ID."
        raise SystemExit(message)
    checkout = path_inside(workspace_root(), relative, "checkout")
    actual = _head_commit(_git_directory(checkout))
    if actual != commit:
        message = f"The checkout is at {actual}, not at the pinned {commit}."
        raise SystemExit(message)
    return checkout


def output_folder(name: str) -> Path:
    """A folder under out/ for output `name`'s files, created on first use."""
    folder = OUTPUT_DIRECTORY / _checked_name(name)
    folder.mkdir(exist_ok=True)
    return folder


def file_reference(path: Path) -> dict[str, str]:
    """`{"file": …}` for a file under out/, as an uploaded output's value names it."""
    relative = path.resolve().relative_to(OUTPUT_DIRECTORY.resolve())
    return {"file": relative.as_posix()}


def derived_data(digest: str) -> Path:
    """The PC's folder for derived data named by `digest` (`sha256:` and 64 lowercase hex
    digits), created on first use. Write into it atomically: another run may read it."""
    match = _DIGEST.fullmatch(digest)
    if match is None:
        message = f"{digest!r} is not a SHA-256 digest."
        raise ValueError(message)
    return _derived_folder("entries", match["hex"])


def derived_work_folder(name: str) -> Path:
    """The PC's folder for a tool's own state between runs, created on first use. Names are
    lowercase letters, digits, '.', '_' and '-'."""
    if _WORK_NAME.fullmatch(name) is None:
        message = f"{name!r} is not a work folder name."
        raise ValueError(message)
    return _derived_folder("work", name)


def model_folder() -> Path:
    """The PC's model files, fetched at install time; read only."""
    return Path(_request_document()["model_folder"])


def model() -> dict[str, Any] | None:
    """An embedding tool's model as its reviewed header names it: `location`, `id`,
    `revision` (the checkpoint's commit) and `dimension`. Load exactly this checkpoint
    from `model_folder()`. `None` for a tool that uses no model."""
    named = _request_document().get("model")
    return dict(named) if isinstance(named, dict) else None


def _git_directory(checkout: Path) -> Path:
    marker = checkout / ".git"
    if marker.is_dir():
        return marker
    if marker.is_file():
        text = marker.read_text(encoding="utf-8").strip()
        if text.startswith("gitdir:"):
            return (checkout / text.removeprefix("gitdir:").strip()).resolve()
    message = "The checkout is not a git clone: it has no .git."
    raise SystemExit(message)


def _head_commit(git: Path) -> str:
    head = (git / "HEAD").read_text(encoding="utf-8").strip()
    if _COMMIT.fullmatch(head):
        return head
    if not head.startswith("ref: "):
        message = "The checkout's HEAD names no commit."
        raise SystemExit(message)
    ref = head.removeprefix("ref: ")
    common = git
    if (git / "commondir").is_file():
        common = (git / (git / "commondir").read_text(encoding="utf-8").strip()).resolve()
    for folder in (git, common):
        loose = folder / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip()
    packed = common / "packed-refs"
    if packed.is_file():
        for line in packed.read_text(encoding="utf-8").splitlines():
            parts = line.split(" ")
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    message = f"The checkout's branch {ref} names no commit."
    raise SystemExit(message)


def _derived_folder(*parts: str) -> Path:
    folder = Path(_request_document()["derived_data_folder"]).joinpath(*parts)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@cache
def _request_document() -> dict[str, Any]:
    """request.json, read and checked once per run: it may hold large inputs."""
    request = json.loads((RUN_FOLDER / "request.json").read_text(encoding="utf-8"))
    if request.get("format") != IO_FORMAT:
        message = f"The request is not {IO_FORMAT}."
        raise ValueError(message)
    return request


def _checked_name(name: str) -> str:
    if not name or not all(character.islower() or character.isdigit() or character == "_" for character in name):
        message = f"{name!r} is not an input or output name."
        raise ValueError(message)
    return name
