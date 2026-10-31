"""Whether an item version is current for the DMW process ontology 1.0.0 (V21, AR-01): it
names only terms the running release declares, keeps no leftover `inference`, and so does
every version it pins, however far down, as a run reads it. Pure over the stores it is
given; synchronous, for a worker thread."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.project.item_contents import OntologyModuleContent, ShapesContent
from dmw.content.project.item_files import read_item_file
from dmw.content.project.project_repository import list_item_files
from dmw.content.upgrades.process_ontology_1.rewrites import has_leftover_inference
from dmw.content.upgrades.undeclared_process_terms import undeclared_process_terms
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import MutableMapping, Sequence

    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import VersionStore


def is_current(
    store: VersionStore,
    commit: GitObjectId,
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    others: Sequence[VersionStore] = (),
) -> bool:
    """Whether a content version names only terms the running ontology declares, and no
    process item says `inference: none`, in its items and in every version they pin,
    looked up in `store` and `others` (`reaches_old_terms`). `known` holds each answer by
    blob, which no commit changes, so only files new since an earlier answer are read."""
    stores = (store, *others)
    return not any(
        reaches_old_terms(stored.file.blob, stores, codec, known)
        for stored in list_item_files(store, commit)
    )


def reaches_old_terms(
    blob: GitObjectId,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
) -> bool:
    """Whether an item version needs a next version, or a version it pins does, however far
    down: what a run of it reads (AR-01's reachable references). A version none of `stores`
    holds, or that does not read as an item, counts as current; `known` caches by blob,
    only answers that do not rest on such a version, since a wider set of stores may hold
    it."""
    return _reaches(blob, stores, codec, known) is True


def _reaches(
    blob: GitObjectId,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
) -> bool | None:
    """`reaches_old_terms`, with `None` where the answer rests on a version `stores` lack."""
    cached = known.get(blob)
    if cached is not None:
        return cached
    content = next((found for found in (s.read_blob(blob) for s in stores) if found), None)
    answer = None if content is None else _answer(content, stores, codec, known)
    if answer is not None:
        known[blob] = answer
    return answer


def _answer(
    content: bytes,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
) -> bool | None:
    try:
        if needs_next_version(content, codec):
            return True
        pins = exact_pins(read_item_file(content).content)
    except DmwError:
        return False
    unknown = False
    for pin in pins:
        below = _reaches(pinned_version(pin), stores, codec, known)
        if below is True:
            return True
        unknown = unknown or below is None
    return None if unknown else False


def exact_pins(item: AnyItemContent) -> list[str]:
    """The exact versions the item depends on (`structured_references`), as a run does: not
    the versions it records it comes from (FR-WF-7). A library pin of a bindings artifact is a
    collection version, which the library closure follows."""
    if isinstance(item, OntologyModuleContent | ShapesContent):
        return []
    fields = item.model_dump(mode="json", by_alias=True)
    references = structured_references(fields, {}, purpose=ReferencePurpose.RUN)
    return sorted({pin for _path, pin in references})


def pinned_version(pin: str) -> GitObjectId:
    return GitObjectId(pin.rsplit("@", 1)[1])


def needs_next_version(content: bytes, codec: ItemFileCodec) -> bool:
    """Whether an item file names a term outside 1.0.0 or keeps a leftover `inference`."""
    return bool(undeclared_process_terms(content, codec)) or has_leftover_inference(
        read_item_file(content).content
    )
