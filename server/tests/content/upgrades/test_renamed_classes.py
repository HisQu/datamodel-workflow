"""Renamed process classes (audit Q03, Q10; `renamed_classes.py`): a stored version that
names a renamed class's old IRI is read with its replacement, and the process ontology
upgrade rewrites the text that names it. The library's history names the old classes as it
recorded them, so the mechanism is proved on it."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.fitting import fills
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.graph.declaration_triples import declaration_statements
from dmw.content.process.graph.renamed_classes import RENAMED_CLASSES
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.project.item_contents import (
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.project import read_item_file
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.search.attached import AttachedKind
from dmw.content.upgrades.process_ontology_1.rewrites import rewrite_item
from dmw.content.upgrades.undeclared_process_terms import undeclared_process_terms
from dmw.kernel.rdf import Iri
from dmw.seeding.change_set_history import read_history_folder
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.project.item_files import ItemFileCodec

LIBRARY: Final = Path(__file__).resolve().parents[3] / "seed" / "library"
OLD: Final = PROCESS_NAMESPACE


@pytest.fixture(scope="module")
def codec() -> ItemFileCodec:
    return item_file_codec()


def test_each_old_class_names_a_class_the_ontology_declares() -> None:
    # Spec: Q03, Q10: the five renames, and the ontology keeps none of the old names.
    assert {
        old.removeprefix(OLD): new.removeprefix(OLD) for old, new in RENAMED_CLASSES.items()
    } == {
        "Artifact": "CuratedFile",
        "ExtractionResult": "ExtractedStatements",
        "RecordedResult": "ResultReference",
        "DerivedData": "HostDerivedData",
        "DerivedRecords": "CorpusDerivedRecords",
    }
    assert {new.removeprefix(OLD) for new in RENAMED_CLASSES.values()} <= DMWP.declared
    assert not {old.removeprefix(OLD) for old in RENAMED_CLASSES} & DMWP.declared


def test_a_type_reference_keeps_an_old_class_and_fits_as_its_replacement() -> None:
    # Spec: Q03: a stored version keeps the IRI it was written with, so it writes back byte
    # for byte, and the type model reads it as its replacement, so it still fits.
    old, held = f"{OLD}RecordedResult", f"{OLD}Artifact"
    types = core_types()

    assert TypeRef.model_validate({"type": old}).type == old
    assert GivenType.model_validate({"types": [old]}).types == (old,)
    change_set = TypeRef.model_validate({"type": DMWP.term("ChangeSet").value, "holds": [held]})
    assert change_set.holds == (held,)
    assert types.base_of(old) is BaseType.RECORDED_RESULT
    assert types.is_a(old, DMWP.term("ResultReference").value)
    assert types.is_a(DMWP.term("ResultReference").value, old)
    assert types.is_a(item_class(ProjectItemKind.ARTIFACT), held)


def test_a_class_below_an_old_class_is_below_its_replacement() -> None:
    # Spec: Q10: a module written before the rename extends the old IRI; its class is the
    # replacement's data type, with its base (review R3-3).
    module = (
        "@prefix owl: <http://www.w3.org/2002/07/owl#> ."
        " @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> ."
        f" <urn:fictional:Result> a owl:Class ; rdfs:subClassOf <{OLD}ExtractionResult> ."
    )
    parsed = OxigraphRdfSyntax().parse_turtle(module.encode(), maximum_triples=10)
    types = core_types().extended(parsed.triples)
    statements = DMWP.term("ExtractedStatements").value

    assert types.is_data_type("urn:fictional:Result")
    assert types.base_of("urn:fictional:Result") == types.base_of(statements) is not None
    assert fills(GivenType(types=("urn:fictional:Result",)), TypeRef(type=statements), types)


def test_a_core_pinned_before_the_renames_reads_as_todays() -> None:
    # Spec: Q03, Q10: a closure pinned to a core that declares the old names answers every
    # type question as today's core does, by either name (review R3-3).
    old_core = DMWP.turtle
    for old, new in RENAMED_CLASSES.items():
        old_core = re.sub(
            rf"dmwp:{new.removeprefix(OLD)}\b".encode(),
            f"dmwp:{old.removeprefix(OLD)}".encode(),
            old_core,
        )
    assert old_core != DMWP.turtle
    pinned, today = core_types(old_core), core_types()

    for old, new in RENAMED_CLASSES.items():
        for iri in (old, new):
            assert pinned.is_data_type(iri) == today.is_data_type(iri)
            assert pinned.base_of(iri) == today.base_of(iri)
            assert pinned.classes_of(iri) == today.classes_of(iri)


def test_an_old_search_link_names_the_same_attached_kind() -> None:
    # Spec: Q03: the search filter `attached` takes a class IRI the web app sent before.
    assert AttachedKind.of_iri(f"{OLD}ExtractionResult") is AttachedKind.EXTRACTION_RESULT
    assert AttachedKind.EXTRACTION_RESULT.iri == DMWP.term("ExtractedStatements")


def _library_files() -> Iterator[bytes]:
    """Every item version the library's history records, and its current items as a server
    holds them from before the sweep: with the old names."""
    for history in read_history_folder(LIBRARY / "history"):
        for change_set in history.change_sets:
            for item in change_set.items:
                if item.file is not None:
                    yield item.file.encode()
    for path in sorted((LIBRARY / "items").rglob("*")):
        if path.is_file():
            yield _renamed(path.read_bytes(), {new: old for old, new in RENAMED_CLASSES.items()})


def _renamed(file: bytes, names: dict[str, str]) -> bytes:
    text = file.decode()
    for old, new in names.items():
        name, current = old.removeprefix(OLD), new.removeprefix(OLD)
        pattern = rf"(dmwp:|{re.escape(OLD)}){name}(?![\w-])"
        text = re.sub(pattern, rf"\g<1>{current}", text)
    return text.encode()


def _with_new_names(file: bytes) -> bytes:
    """The file as it is written today: each old class by its new name."""
    return _renamed(file, dict(RENAMED_CLASSES))


def test_the_upgrade_rewrites_the_library_where_it_names_an_old_class(
    codec: ItemFileCodec,
) -> None:
    # Spec: Q03: the upgrade rewrites a current item that names an old class, in type
    # references and in text, release 2's terms with it; each library version, history
    # included, then names only declared terms, and means what it meant.
    rewritten_kinds: set[str] = set()
    for file in _library_files():
        today = _with_new_names(file)
        if today == file:
            continue
        as_written = not undeclared_process_terms(today, codec)
        item = read_item_file(file)
        rewrite = rewrite_item(file, codec)

        assert rewrite.judgements == (), type(item.content).__name__
        assert rewrite.content is not None, type(item.content).__name__
        upgraded = codec.serialise(item.item_id, rewrite.content)
        assert not undeclared_process_terms(upgraded, codec)
        if as_written and not isinstance(
            rewrite.content, ShapesContent | OntologyModuleContent | FewShotExampleContent
        ):
            assert rewrite.content == read_item_file(today).content
        rewritten_kinds.add(type(item.content).__name__)

    assert {
        "CompetencyQuestionContent",
        "ShapesContent",
        "StepContent",
        "WorkflowContent",
    } <= rewritten_kinds


def test_declaration_triples_project_renamed_classes_as_their_replacements() -> None:
    # Spec: Q03, Q10: stored and historical versions keep their old IRIs byte for byte, while
    # the process graph speaks today's process ontology so cardinality checks conform on
    # upgrades and historical pins.
    subject = Iri("https://dmw.example.org/items/wf/versions/1")
    inputs = (
        InputDeclaration(
            name="result",
            label="Result",
            description="A stored pre-rename input.",
            accepts=(
                TypeRef(type=f"{OLD}RecordedResult"),
                TypeRef(type=DMWP.term("ChangeSet").value, holds=(f"{OLD}Artifact",)),
            ),
            required=True,
        ),
    )
    triples = list(declaration_statements(subject, inputs, ()))
    values = {
        obj.value
        for _s, pred, obj in triples
        if pred in {DMWP.term("valueType"), DMWP.term("holds")} and isinstance(obj, Iri)
    }

    assert DMWP.term("ResultReference").value in values
    assert DMWP.term("CuratedFile").value in values
    assert f"{OLD}RecordedResult" not in values
    assert f"{OLD}Artifact" not in values
