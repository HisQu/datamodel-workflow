"""dmw_tool_sdk: the module a DMW Python tool imports to read its run and hand back its result
(processes.md P-2, P-6). The DMW server sends it with every tool run; the connector puts it into
the run folder beside the tool and changes nothing in it.

    from dmw_tool_sdk import read_request, write_result
    request = read_request()
    write_result({"expanded": expand(request["inputs"]["units"])})

Two files describe the run. `request.json` is the server's: the tool, its parameters, its inputs
and its model, in the format this SDK version reads. `run.json` is the connector's: where the run
folder's parts are on this PC, the workspace the PC owner opened (if any), the workspace files it
copied in and the input files it staged and checked. Neither holds a credential.

Inputs come as values. A `workspace_file` input is a file the PC owner's workspace holds; the
connector copied it into the run folder and hashed it: `input_file(name)` is its path. A frozen
source scope is a repeatable iterable of text units; a frozen source version is a folder of its
selected files. Outputs too large for a value (a corpus import) are files under
`output_folder(name)`, named in the result by `file_reference(path)`; the connector uploads them.

A tool that reads another team's files from a git clone in the workspace pins them by
commit: `pinned_checkout(relative, commit)` is the clone, refused unless it is at that
commit, and `path_inside(root, relative, what)` resolves a path inside it.

Data a tool derives and keeps on the PC across runs (an index) goes into
`derived_data(digest)`, named by the digest its `derived` value records, so a later run
finds it again; `derived_work_folder(name)` keeps a tool's state between runs. Models
fetched before the run are read from `model_folder()`; a tool run has no network.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, TypedDict

if TYPE_CHECKING:
    from collections.abc import Iterator

sdk_version: Final = "dmw-tool-sdk/3"
REQUEST_FORMAT: Final = "dmw-tool-request/2"
"""`request.json`, written by the server that sends this SDK."""
RUN_FORMAT: Final = "dmw-run/1"
"""`run.json`, written by the connector."""
RESULT_FORMAT: Final = "dmw-tool-io/1"
"""`out/result.json`, read by the connector."""
SOURCE_SCOPE_FORMAT: Final = "dmw-source-scope/1"
SOURCE_VERSION_FORMAT: Final = "dmw-source-version/1"
CORPUS_DOCUMENTS: Final = "corpus_documents"
"""A frozen scope of a whole corpus's document files, read as their segments' text units."""

_run_folder_text = os.environ.get("DMW_RUN_FOLDER")
if not _run_folder_text:
    message = "DMW_RUN_FOLDER is not set: a DMW tool runs only inside the DMW connector."
    raise RuntimeError(message)
RUN_FOLDER: Final = Path(_run_folder_text)
OUTPUT_DIRECTORY: Final = RUN_FOLDER / "out"
INPUT_DIRECTORY: Final = RUN_FOLDER / "inputs"
_LISTING_LINE_BYTES: Final = 16 * 1024
_DIGEST: Final = re.compile(r"(?:sha256:)?(?P<hex>[0-9a-f]{64})")
_WORK_NAME: Final = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")
_COMMIT: Final = re.compile(r"[0-9a-f]{40}")


def read_request() -> dict[str, Any]:
    """The run's request: the tool's name and VersionRef, its parameters (declared
    defaults already applied by the server), its inputs by name, as values, and the
    workspace (`None` unless the PC owner let tools use a folder of theirs)."""
    request = _document("request.json", REQUEST_FORMAT)
    return {
        "tool": request["tool"],
        "parameters": request["parameters"],
        "inputs": {name: _input(name, entry) for name, entry in request["inputs"].items()},
        "workspace": _document("run.json", RUN_FORMAT)["workspace"],
    }


def iter_text_units(name: str) -> Iterator[dict[str, Any]]:
    """Iterate inline or scoped text units, one body at a time, without network."""
    yield from read_request()["inputs"][name]


def scope_digest(name: str) -> str | None:
    """The frozen scope digest, or None for an inline input."""
    value = _frozen_scope(name)
    return None if value is None else str(value["scope_digest"])


def scope_of(name: str) -> dict[str, object] | None:
    """What the server froze for a scoped input: the source scope, or a descriptor such as
    frozen derived records' set and items; None for an inline input."""
    value = _frozen_scope(name)
    scope = None if value is None else value.get("scope")
    return scope if isinstance(scope, dict) else None


class _SourceUnits:
    """A frozen source scope's units, read from the files the connector staged and checked,
    in the scope's order: repeatable, with a complete `len`."""

    def __init__(self, scope_digest: str, unit_count: int, listing: Path) -> None:
        self._listing = listing
        self.scope_digest = scope_digest
        self._count = unit_count

    def __len__(self) -> int:
        return self._count

    def __iter__(self) -> Iterator[dict[str, str | None]]:
        for entry in _listing_entries(self._listing):
            with Path(entry.file).open(encoding="utf-8", newline="") as body:
                text = body.read()
            yield {
                "unit": entry.unit,
                "text": text,
                "text_sha256": entry.digest,
                "source_map": None,
            }


class _CorpusDocumentUnits:
    """A whole corpus as its document files (`corpus_documents`), staged and checked by the
    connector, read as the text units a scope of segments gave: each segment of the `segments`
    types as `<document>#<segment path>`, depth first in text order, or each whole document
    when `segments` is None. Repeatable; `len` counts the units, reading every file once."""

    def __init__(self, scope_digest: str, segments: list[str] | None, listing: Path) -> None:
        self.scope_digest = scope_digest
        self._segments = None if segments is None else frozenset(segments)
        self._listing = listing
        self._count: int | None = None

    def __len__(self) -> int:
        if self._count is None:
            self._count = sum(1 for _ in self)
        return self._count

    def __iter__(self) -> Iterator[dict[str, str | None]]:
        for entry in _listing_entries(self._listing):
            document = json.loads(Path(entry.file).read_text(encoding="utf-8"))
            text: str = document["text"]
            if self._segments is None:
                yield _text_unit(str(entry.unit), text)
                continue
            for path, segment in _segments_of(document["segments"], ()):
                if segment["type"] in self._segments:
                    yield _text_unit(
                        f"{entry.unit}#{path}", text[segment["start"] : segment["end"]]
                    )


class _StoredSegment(TypedDict):
    """A segment as a stored document file holds it (`dmw-corpus-document/1`)."""

    type: str
    ordinal: int | None
    start: int
    end: int
    children: list[_StoredSegment]


def _segments_of(
    segment: _StoredSegment, prefix: tuple[str, ...]
) -> Iterator[tuple[str, _StoredSegment]]:
    """Each segment below `segment` with its path, as the server names it: `type`, or
    `type.ordinal` for a repeated type, steps joined by `/`."""
    for child in segment["children"]:
        ordinal = child["ordinal"]
        path = (*prefix, child["type"] if ordinal is None else f"{child['type']}.{ordinal}")
        yield "/".join(path), child
        yield from _segments_of(child, path)


def _text_unit(unit: str, text: str) -> dict[str, str | None]:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return {"unit": unit, "text": text, "text_sha256": f"sha256:{digest}", "source_map": None}


class _StagedFile:
    """One line of a staged listing: the file the connector checked and wrote, its digest and
    the label the server gave it (a frozen scope's unit)."""

    __slots__ = ("digest", "file", "unit")

    def __init__(self, line: str) -> None:
        entry: object = json.loads(line)
        if not isinstance(entry, dict):
            message = "A staged listing line is not an object."
            raise TypeError(message)
        label = entry.get("label")
        self.file = str(entry["file"])
        self.digest = str(entry["digest"])
        self.unit = str(label["unit"]) if isinstance(label, dict) and "unit" in label else None


def _input(name: str, entry: dict[str, Any]) -> Any:
    run = _document("run.json", RUN_FORMAT)
    if entry.get("workspace_file") is True:
        return dict(run["workspace_files"][name])
    value = entry["value"]
    if entry.get("files") is not True:
        return value
    staged = run["file_sets"][name]
    scope = value.get("scope")
    if value.get("format") == SOURCE_SCOPE_FORMAT and isinstance(scope, dict):
        if scope.get("kind") == CORPUS_DOCUMENTS:
            listing = Path(staged["listing"])
            return _CorpusDocumentUnits(value["scope_digest"], scope.get("segments"), listing)
        return _SourceUnits(value["scope_digest"], value["unit_count"], Path(staged["listing"]))
    if value.get("format") == SOURCE_VERSION_FORMAT:
        return {
            "format": "dmw-local-source-version/1",
            "directory": str(Path(staged["folder"]) / "files"),
            "source": value["source"],
            "commit": value["commit"],
            "paths": list(value["paths"]),
            "file_count": value["selected_count"],
        }
    return {
        "format": "dmw-local-files/1",
        "folder": staged["folder"],
        "listing": staged["listing"],
        "value": value,
    }


def _frozen_scope(name: str) -> dict[str, object] | None:
    entry = _document("request.json", REQUEST_FORMAT)["inputs"][name]
    value = entry.get("value")
    if (
        entry.get("files") is True
        and isinstance(value, dict)
        and value.get("format") == SOURCE_SCOPE_FORMAT
    ):
        return value
    return None


def _listing_entries(listing: Path) -> Iterator[_StagedFile]:
    """The checked listing the connector wrote for a staged input: one JSON object a line,
    each with the staged `file`."""
    with listing.open(encoding="utf-8") as lines:
        while line := lines.readline(_LISTING_LINE_BYTES + 1):
            if len(line) > _LISTING_LINE_BYTES or not line.endswith("\n"):
                message = "A staged listing line exceeds its bound or is incomplete."
                raise ValueError(message)
            yield _StagedFile(line)


def write_result(outputs: dict[str, Any]) -> None:
    """Hand the outputs back, by output name. Call it once, at the end; the connector reads
    it after the tool exits with code 0."""
    result = json.dumps({"format": RESULT_FORMAT, "outputs": outputs}, ensure_ascii=False)
    (OUTPUT_DIRECTORY / "result.json").write_text(result, encoding="utf-8")


def report_progress(done: int, total: int) -> None:
    """How much of its work the tool has done, such as documents converted of all: the
    Thread's step shows it as a progress bar (F67). Cheap enough to call for every document;
    the connector reads the latest count about once a second."""
    file = Path(_document("run.json", RUN_FORMAT)["progress_file"])
    following = file.with_name(f"{file.name}.next")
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
    workspace = _document("run.json", RUN_FORMAT)["workspace"]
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
    """The PC's model files, fetched before the run; read only."""
    return Path(_document("run.json", RUN_FORMAT)["model_folder"])


def model() -> dict[str, Any] | None:
    """An embedding tool's model as its reviewed header names it: `location`, `id`,
    `revision` (the checkpoint's commit) and `dimension`. Load exactly this checkpoint
    from `model_folder()`. `None` for a tool that uses no model."""
    named = _document("request.json", REQUEST_FORMAT).get("model")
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
    folder = Path(_document("run.json", RUN_FORMAT)["derived_data_folder"]).joinpath(*parts)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@cache
def _document(name: str, expected: str) -> dict[str, Any]:
    """`request.json` or `run.json`, read and checked once per run: the request may hold
    large inputs."""
    document = json.loads((RUN_FOLDER / name).read_text(encoding="utf-8"))
    if not isinstance(document, dict) or document.get("format") != expected:
        message = f"{name} is not {expected}."
        raise ValueError(message)
    return document


def _checked_name(name: str) -> str:
    if not name or not all(
        character.islower() or character.isdigit() or character == "_" for character in name
    ):
        message = f"{name!r} is not an input or output name."
        raise ValueError(message)
    return name
