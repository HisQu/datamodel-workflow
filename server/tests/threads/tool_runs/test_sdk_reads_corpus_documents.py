"""F162: a step that takes the whole corpus gets the corpus version's document files, one per
document, and the server's SDK gives its tool the same text units a scope of segments gave:
each head and subentry as `<document>#<segment path>` with its text (Johannes, 3 Nov 13:12: "a
step that takes the whole corpus so i would expect a corpus fetch thats fast and simple"). The
units here come from module B's own segment walk over the documents, so the SDK must agree with
the server on paths, order and code points, in both runtimes. Fictional documents only."""

from __future__ import annotations

import shutil
import sys
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.corpus.serialisation import serialise_document
from dmw.content.domain.documents import CorpusDocument, Segment, segment_paths
from dmw.content.public.process import ValueKind
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.refs import SegmentRef, VersionRef
from dmw.threads.domain.tool_turn_entries import ToolRunPlan
from dmw.threads.protocol.run_files import RunFile, StagedFile, StagedFileSet
from dmw.threads.protocol.tool_turns import ToolModelUse
from dmw.threads.tool_runs.request_document import request_text
from tests.threads.tool_runs.test_sdk_reads_a_run import SDK, _run, _sha256, _value

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

SEGMENTS: Final = ("head", "subentry")
SCOPE: Final[JsonValue] = {
    "kind": "corpus_documents",
    "without_records": "corpus-vectors/1",
    "segments": list(SEGMENTS),
}

PYTHON_TOOL: Final = """
from dmw_tool_sdk import iter_text_units, report_progress, write_result
write_result({"units": list(iter_text_units("units"))})
report_progress(2, 2)
"""

NODE_TOOL: Final = """
import { iterTextUnits, reportProgress, writeResult } from "./dmw-tool-sdk.mjs";
writeResult({ units: [...iterTextUnits("units")] });
reportProgress(2, 2);
"""


def _register(item: int, head: str, subentries: tuple[str, ...]) -> CorpusDocument:
    """A fictional register entry: a head and numbered subentries, spans in code points."""
    text = "\n".join((head, *subentries))
    children = [Segment("head", None, 0, len(head), ())]
    start = len(head) + 1
    for ordinal, subentry in enumerate(subentries, start=1):
        children.append(Segment("subentry", ordinal, start, start + len(subentry), ()))
        start += len(subentry) + 1
    return CorpusDocument(
        item_id=ItemId.parse(f"01a00000-0000-7000-8000-{item:012x}"),
        key=f"fictional-{item}",
        metadata={},
        text=text,
        root_segment=Segment("entry", None, 0, len(text), tuple(children)),
    )


DOCUMENTS: Final = (
    # A letter outside the Basic Multilingual Plane: code points, not UTF-16 units.
    _register(1, "Ortwin \U0001d509abelmann, Valdoria.", ("1. Invented grant.",)),
    _register(2, "Konrad of Fabula.", ("1. Invented letter.", "2. Invented see.")),
)


def _expected(references: list[VersionRef]) -> list[JsonValue]:
    """The heads and subentries module B itself finds in each document, in text order."""
    units: list[JsonValue] = []
    for reference, document in zip(references, DOCUMENTS, strict=True):
        for path in segment_paths(document.root_segment):
            segment = document.root_segment.descendant(path)
            assert segment is not None
            if segment.segment_type in SEGMENTS:
                text = document.text_of(segment)
                unit = str(SegmentRef(document=reference, segment_path=path))
                units.append(
                    {
                        "unit": unit,
                        "text": text,
                        "text_sha256": _sha256(text.encode()),
                        "source_map": None,
                    }
                )
    return units


def _run_folder(folder: Path) -> list[VersionRef]:
    """A run folder whose `units` input is the corpus documents as the connector stages them:
    each document's stored file, labelled with its reference."""
    for part in ("out", "tmp", "derived", "models"):
        (folder / part).mkdir()
    listings = folder / "listings"
    listings.mkdir()
    lines: list[str] = []
    references: list[VersionRef] = []
    for index, document in enumerate(DOCUMENTS):
        data = serialise_document(document)
        reference = VersionRef.parse(f"{document.item_id}@{index + 1:040x}")
        references.append(reference)
        path = f"units/{index:08d}"
        staged = folder / "inputs" / "units" / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(data)
        line = StagedFile(
            path=path,
            digest=_sha256(data),
            size_bytes=len(data),
            label={"unit": str(reference), "kind": "corpus_document"},
            file=str(staged),
        )
        lines.append(compact_json_text(line.model_dump(mode="json")) + "\n")
    (listings / "units.jsonl").write_text("".join(lines), encoding="utf-8")
    scope: JsonValue = {
        "format": "dmw-source-scope/1",
        "scope": SCOPE,
        "scope_digest": "sha256:" + "b" * 64,
        "unit_count": len(DOCUMENTS),
    }
    plan = ToolRunPlan(
        tool="expander@1",
        tool_name="expander",
        model_use=ToolModelUse.NONE,
        parameters={},
        inputs={"units": _value(ValueKind.TEXT_UNITS, scope)},
        outputs={},
        limits=None,
        run_digest=jcs_digest({}),
    )
    run = RunFile(
        format="dmw-run/1",
        run_folder=str(folder),
        output_folder=str(folder / "out"),
        temporary_folder=str(folder / "tmp"),
        progress_file=str(folder / "tmp" / "progress.json"),
        derived_data_folder=str(folder / "derived"),
        model_folder=str(folder / "models"),
        workspace=None,
        workspace_files={},
        file_sets={
            "units": StagedFileSet(
                folder=str(folder / "inputs" / "units"),
                listing=str(listings / "units.jsonl"),
                file_count=len(DOCUMENTS),
            )
        },
    )
    (folder / "request.json").write_text(
        request_text(plan, file_set_inputs={"units"}), encoding="utf-8"
    )
    (folder / "run.json").write_text(run.model_dump_json(), encoding="utf-8")
    return references


def test_a_python_tool_reads_the_corpus_documents_as_heads_and_subentries(tmp_path: Path) -> None:
    references = _run_folder(tmp_path)
    (tmp_path / "dmw_tool_sdk.py").write_bytes(SDK.joinpath("dmw_tool_sdk.py").read_bytes())
    (tmp_path / "expander.py").write_text(PYTHON_TOOL, encoding="utf-8")
    assert _run([sys.executable, "expander.py"], tmp_path) == {"units": _expected(references)}


def test_a_node_tool_reads_the_corpus_documents_as_heads_and_subentries(tmp_path: Path) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    references = _run_folder(tmp_path)
    (tmp_path / "dmw-tool-sdk.mjs").write_bytes(SDK.joinpath("dmw-tool-sdk.mjs").read_bytes())
    (tmp_path / "expander.mjs").write_text(NODE_TOOL, encoding="utf-8")
    assert _run([node, "expander.mjs"], tmp_path) == {"units": _expected(references)}
