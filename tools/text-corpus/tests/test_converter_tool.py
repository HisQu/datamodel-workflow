"""The DMW library's converter tool (server/seed/library/items/tools/convert-text-documents.py)
tells the person checking an import which files it left out, and, when nothing is left to
import, why and what helps instead of trying again."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dmw_text_corpus.conversion import convert
from dmw_text_corpus.rules import default_rules_value, rules_from_value

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

    from dmw_text_corpus.findings import Findings

REPOSITORY = Path(__file__).resolve().parents[3]
TOOL = REPOSITORY / "server/seed/library/items/tools/convert-text-documents.py"
SDK = REPOSITORY / "server/src/dmw/threads/tool_runs/sdk"


def _tool(monkeypatch: pytest.MonkeyPatch, run_folder: Path) -> ModuleType:
    """The tool as a module; the SDK it imports wants the run folder a connector gives."""
    monkeypatch.setenv("DMW_RUN_FOLDER", str(run_folder))
    monkeypatch.delitem(sys.modules, "dmw_tool_sdk", raising=False)
    if str(SDK) not in sys.path:
        sys.path.append(str(SDK))
    spec = importlib.util.spec_from_file_location("convert_text_documents", TOOL)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _converted(folder: Path, tmp_path: Path) -> Findings:
    rules = rules_from_value(default_rules_value())
    return convert(folder, rules, tmp_path / "documents.jsonl")


def test_a_mixed_upload_names_the_files_left_out_in_one_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "upload"
    folder.mkdir()
    (folder / "notes.txt").write_text("A note.", encoding="utf-8")
    for index in range(7):
        (folder / f"sheet-{index}.xlsx").write_bytes(b"PK")
    tool = _tool(monkeypatch, tmp_path)

    sentence = tool.left_out_sentence(_converted(folder, tmp_path))

    assert sentence.startswith("Left out 7 files of a type this import doesn't read (it reads ")
    assert ".txt" in sentence
    assert (
        "sheet-0.xlsx, sheet-1.xlsx, sheet-2.xlsx, sheet-3.xlsx, sheet-4.xlsx and 2 more."
        in sentence
    )


def test_an_upload_the_rules_read_none_of_says_trying_again_wont_help(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "upload"
    folder.mkdir()
    (folder / "picture.png").write_bytes(b"\x89PNG")
    tool = _tool(monkeypatch, tmp_path)
    findings = _converted(folder, tmp_path)

    message = tool.nothing_to_import(findings, tool.left_out_sentence(findings))

    assert message.startswith(
        "No document to import: none of the files is a type this import reads."
    )
    assert "Trying again won't help" in message
    assert "picture.png" in message


def test_files_without_readable_text_point_to_other_files_or_text_recognition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "upload"
    folder.mkdir()
    (folder / "broken.pdf").write_bytes(b"%PDF-1.4 not really")
    tool = _tool(monkeypatch, tmp_path)
    findings = _converted(folder, tmp_path)

    message = tool.nothing_to_import(findings, tool.left_out_sentence(findings))

    assert message.startswith("No document to import: the files hold no text DMW can read")
    assert "Trying again won't help" in message
    assert "text recognition (OCR) outside DMW" in message


LAW_CODE = (
    "Ordnung der fiktiven Gilde\n\n"
    "§ 1 Name\n\nDie Gilde führt den Namen Gilde der Kartenmacher.\n\n"
    "§ 2 Zweck\n\nSie pflegt alte Karten.\n\nSie berät ihre Mitglieder.\n"
)


def test_a_flat_document_looks_poor_and_the_note_shows_its_opening(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "upload"
    folder.mkdir()
    (folder / "ordnung.txt").write_text(LAW_CODE, encoding="utf-8")
    tool = _tool(monkeypatch, tmp_path)
    findings = _converted(folder, tmp_path)

    note = tool.poor_segments_note(tmp_path / "documents.jsonl")

    assert tool.looks_poor(findings)
    assert note.startswith("The segments look poor:")
    assert '"Improve the segmentation"' in note
    assert "§ 1 Name\n\nDie Gilde" in note


def test_a_document_whose_headings_the_rules_cut_does_not_look_poor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "upload"
    folder.mkdir()
    (folder / "ordnung.md").write_text(LAW_CODE.replace("§ ", "# § "), encoding="utf-8")
    tool = _tool(monkeypatch, tmp_path)

    assert not tool.looks_poor(_converted(folder, tmp_path))
