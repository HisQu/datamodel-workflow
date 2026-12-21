"""An import renames each module of the imported repository whose file it leaves as it is and
whose stored name still says a version number (#284), in the same change set, and its pin then
names the renamed item, so the next import sees no edit made in DMW. A module edited in DMW
keeps its pin's hash and stays an edit; a name without a number gets no edit. Pure; fictional
pins and modules."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Final

from dmw.content.project.item_contents import OntologyModuleContent
from dmw.content.services.project.upstream_import_edits import (
    ImportedFiles,
    edited_since_import,
)
from dmw.content.term_alignment.upstream_imports import ModuleSource, PlannedImport
from dmw.content.term_alignment.upstream_modules import UpstreamModule, UpstreamModules
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.seed.seed_files import item_file_codec

REPOSITORY: Final = "https://github.com/Fictional/Ontology"
FILE: Final = "@prefix fo: <https://example.org/fictional#> .\nfo:Abbey a fo:Class .\n"
NEW_FILE: Final = FILE + "fo:Priory a fo:Class .\n"
CODEC: Final = item_file_codec()


@dataclass(frozen=True, slots=True)
class _Stored:
    reference: VersionRef
    content: OntologyModuleContent
    stored_sha256: str


def _module(name: str, turtle: str = FILE) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name=name, turtle=turtle)


def _sha(item_id: ItemId, content: OntologyModuleContent) -> str:
    return hashlib.sha256(CODEC.serialise(item_id, content)).hexdigest()


def _stored(item_id: ItemId, content: OntologyModuleContent) -> _Stored:
    version = VersionRef(item_id=item_id, version=GitObjectId("c" * 40))
    return _Stored(reference=version, content=content, stored_sha256=_sha(item_id, content))


def _pin(item_id: ItemId, path: str, item_sha256: str) -> UpstreamModule:
    return UpstreamModule(
        module=str(item_id),
        repository=REPOSITORY,
        commit="b" * 40,
        path=path,
        sha256=hashlib.sha256(FILE.encode()).hexdigest(),
        item_sha256=item_sha256,
    )


def test_an_import_renames_a_module_it_leaves_whose_name_says_a_version() -> None:
    moved, left, plain = ItemId.generate(), ItemId.generate(), ItemId.generate()
    stored = {
        str(moved): _stored(moved, _module("Fictional core")),
        str(left): _stored(left, _module("Fictional events 0.11.0")),
        str(plain): _stored(plain, _module("Fictional places")),
    }
    pins = tuple(
        _pin(item_id, f"{item_id}.ttl", stored[str(item_id)].stored_sha256)
        for item_id in (moved, left, plain)
    )
    plan = PlannedImport(
        pins=UpstreamModules(modules=pins), changed=(ModuleSource(pin=pins[0], text=NEW_FILE),)
    )
    files = ImportedFiles(
        CODEC, {key: (item.reference.item_id, item.content) for key, item in stored.items()}
    )

    edits, kept = files.renamed(plan, stored)

    assert [edit.item_id for edit in edits] == [str(left)]
    renamed = edits[0].content
    assert isinstance(renamed, OntologyModuleContent)
    assert renamed.name == "Fictional events"
    after = {str(left): (renamed, _sha(left, renamed))}
    assert edited_since_import(kept, after) == (), "the next import sees no edit made in DMW"
    assert kept[0] == pins[0]
    assert kept[2] == pins[2]


def test_a_module_edited_in_dmw_is_renamed_and_stays_an_edit() -> None:
    edited = ItemId.generate()
    imported = _module("Fictional events 0.11.0")
    ours = _module("Fictional events 0.11.0", FILE + "fo:Grange a fo:Class .\n")
    stored = {str(edited): _stored(edited, ours)}
    pin = _pin(edited, "events.ttl", _sha(edited, imported))
    plan = PlannedImport(pins=UpstreamModules(modules=(pin,)), changed=())
    files = ImportedFiles(CODEC, {str(edited): (edited, stored[str(edited)].content)})

    edits, kept = files.renamed(plan, stored)

    renamed = edits[0].content
    assert isinstance(renamed, OntologyModuleContent)
    assert renamed.name == "Fictional events"
    assert kept == (pin,)
    after = {str(edited): (renamed, _sha(edited, renamed))}
    assert [found[0] for found in edited_since_import(kept, after)] == [pin]
