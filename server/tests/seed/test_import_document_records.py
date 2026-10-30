"""Spec: C2 / TR-C-02, CP-15 ("B's import contract is the only validator"): "Update the corpus
from document records" hands the records to DMW as read, says how many it read and claims
nothing about them; DMW checks them, with the corpus's segmentation, when it proposes the
import. Fictional records only."""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import pytest

TOOL: Final = (
    Path(__file__).resolve().parents[2] / "seed/library/items/tools/import-document-records.py"
)
RECORDS: Final = (
    b'{"key": "fictional-0", "text": "Ortwin Fabelmann cler.", "metadata": {"source": "x"}}\n'
    b'{"key": "fictional-0", "text": "", "metadata": {"pages": 3}}\n'
    b"\n"
)
"""Two records the corpus import refuses (a repeated key, an empty text): not the tool's call."""


def test_the_tool_reads_the_records_and_leaves_their_check_to_dmw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, outputs = tmp_path / "workspace", tmp_path / "outputs"
    workspace.mkdir()
    (workspace / "records.jsonl").write_bytes(RECORDS)
    seen: dict[str, object] = {}
    sdk = types.ModuleType("dmw_tool_sdk")
    sdk.read_request = lambda: {  # type: ignore[attr-defined]
        "inputs": {"path": "records.jsonl"},
        "workspace": {"path": str(workspace)},
    }
    sdk.write_result = lambda result: seen.setdefault("result", result)  # type: ignore[attr-defined]
    sdk.output_folder = lambda name: (outputs / name).mkdir(parents=True) or outputs / name  # type: ignore[attr-defined]
    sdk.file_reference = str  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "dmw_tool_sdk", sdk)
    module = types.ModuleType("import_document_records")
    exec(compile(TOOL.read_bytes(), str(TOOL), "exec"), module.__dict__)  # noqa: S102 - the reviewed tool

    module.main()

    result = seen["result"]
    assert isinstance(result, dict)
    assert result["corpus"]["document_count"] == 2
    assert result["report"].startswith("Records read: 2.")
    assert "ccepted" not in result["report"]
    assert (outputs / "corpus" / "documents.jsonl").read_bytes() == RECORDS
