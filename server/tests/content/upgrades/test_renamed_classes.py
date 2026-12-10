"""Renamed process classes (audit Q03, Q10; `renamed_classes.py`): a stored version that
names a renamed class's old IRI is read with its replacement, and the process ontology
upgrade rewrites the text that names it. The rename sweep fills the table; until then each
test renames today's classes to fictional old IRIs, so the mechanism is proved on the
library's own history before any class is renamed."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.graph import renamed_classes
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.project.item_contents import (
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.public.project import read_item_file
from dmw.content.search.attached import AttachedKind
from dmw.content.upgrades.process_ontology_1.rewrites import rewrite_item
from dmw.content.upgrades.undeclared_process_terms import undeclared_process_terms
from dmw.seeding.change_set_history import read_history_folder
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.project.item_files import ItemFileCodec

LIBRARY: Final = Path(__file__).resolve().parents[3] / "seed" / "library"
SWEEP_CLASSES: Final = ("Artifact", "ExtractionResult", "RecordedResult", "DerivedData")
"""Today's names of the classes the sweep renames, which the library history names."""


def _old(name: str) -> str:
    return f"{name}Before"


@pytest.fixture
def renamed(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Each sweep class as if it had been renamed from a fictional old name to today's."""
    table = {f"{PROCESS_NAMESPACE}{_old(name)}": DMWP.term(name).value for name in SWEEP_CLASSES}
    monkeypatch.setattr(renamed_classes, "RENAMED_CLASSES", table)
    return table


@pytest.fixture(scope="module")
def codec() -> ItemFileCodec:
    return item_file_codec()


def test_a_type_reference_to_an_old_class_reads_as_its_replacement(
    renamed: dict[str, str],
) -> None:
    # Spec: Q03: a stored version keeps the IRI it was written with and still fits.
    old = f"{PROCESS_NAMESPACE}{_old('RecordedResult')}"
    current = renamed[old]
    held = f"{PROCESS_NAMESPACE}{_old('Artifact')}"

    assert TypeRef.model_validate({"type": old}).type == current
    given = GivenType.model_validate({"types": [old]})
    assert given.types == (current,)
    change_set = TypeRef.model_validate({"type": DMWP.term("ChangeSet").value, "holds": [held]})
    assert change_set.holds == (renamed[held],)


def test_an_old_search_link_names_the_same_attached_kind(renamed: dict[str, str]) -> None:
    # Spec: Q03: the search filter `attached` takes a class IRI the web app sent before.
    old = f"{PROCESS_NAMESPACE}{_old('ExtractionResult')}"
    assert renamed[old] == AttachedKind.EXTRACTION_RESULT.iri.value
    assert AttachedKind.of_iri(old) is AttachedKind.EXTRACTION_RESULT


def _library_files() -> Iterator[bytes]:
    """Every item version the library's history records, and its current items."""
    for history in read_history_folder(LIBRARY / "history"):
        for change_set in history.change_sets:
            for item in change_set.items:
                if item.file is not None:
                    yield item.file.encode()
    for path in sorted((LIBRARY / "items").rglob("*")):
        if path.is_file():
            yield path.read_bytes()


def _with_old_names(file: bytes) -> bytes:
    text = file.decode()
    for name in SWEEP_CLASSES:
        pattern = rf"(dmwp:|{re.escape(PROCESS_NAMESPACE)}){name}(?![\w-])"
        text = re.sub(pattern, rf"\g<1>{_old(name)}", text)
    return text.encode()


def test_the_upgrade_rewrites_the_library_where_it_names_an_old_class(
    renamed: dict[str, str],  # noqa: ARG001 - the fixture renames the classes
    codec: ItemFileCodec,
) -> None:
    # Spec: Q03: the upgrade rewrites text that names an old class, release 2's terms with
    # it, and reading takes care of type references; each library version, history
    # included, then names only declared terms, and means what it meant.
    rewritten_kinds: set[str] = set()
    read_kinds: set[str] = set()
    for file in _library_files():
        old_file = _with_old_names(file)
        if old_file == file:
            continue
        as_written = not undeclared_process_terms(file, codec)
        item = read_item_file(old_file)
        rewrite = rewrite_item(old_file, codec)

        assert rewrite.judgements == (), type(item.content).__name__
        if rewrite.content is None:
            # Only type references name an old class, which reading already replaces.
            assert read_item_file(file).content == item.content
            read_kinds.add(type(item.content).__name__)
            continue
        upgraded = codec.serialise(item.item_id, rewrite.content)
        assert not undeclared_process_terms(upgraded, codec)
        if as_written and not isinstance(
            rewrite.content, ShapesContent | OntologyModuleContent | FewShotExampleContent
        ):
            assert rewrite.content == read_item_file(file).content
        rewritten_kinds.add(type(item.content).__name__)

    assert {"CompetencyQuestionContent", "ShapesContent"} <= rewritten_kinds
    assert "WorkflowContent" in read_kinds
