"""Whether an item version is current for the DMW process ontology 1.0.0 (V21, AR-01): it
names only terms the running release declares, keeps no leftover `inference`, and so does
every version it pins, however far down, as a run reads it. Pure over the stores and the
data types it is given (which a declared default is read against, C1-01); synchronous, for a
worker thread."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, final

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

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import VersionStore


@final
class KnownAnswers:
    """`reaches_old_terms`'s answers by blob, kept for each type model they were read with:
    a declared default names a version by the data types it is read against (C1-01), so an
    answer is one of the blob and the types. Models with the same classes share answers."""

    __slots__ = ("_by_model",)

    def __init__(self) -> None:
        self._by_model: dict[str, dict[GitObjectId, bool]] = {}

    def __len__(self) -> int:
        return sum(len(answers) for answers in self._by_model.values())

    def clear(self) -> None:
        self._by_model.clear()

    def of(self, types: TypeModel) -> MutableMapping[GitObjectId, bool]:
        """The answers read with `types`, or with a model of the same classes."""
        digest = hashlib.sha256()
        for iri, parents in sorted(types.parents.items()):
            digest.update("\t".join((iri, *parents)).encode() + b"\n")
        return self._by_model.setdefault(digest.hexdigest(), {})


def is_current(  # noqa: PLR0913 - the version, how it is read, and the cache
    store: VersionStore,
    commit: GitObjectId,
    codec: ItemFileCodec,
    known: KnownAnswers,
    others: Sequence[VersionStore] = (),
    *,
    types: TypeModel,
) -> bool:
    """Whether a content version names only terms the running ontology declares, and no
    process item says `inference: none`, in its items and in every version they pin,
    looked up in `store` and `others` (`reaches_old_terms`), read with the version's data
    `types`. `known` holds each answer by blob and types, which no commit changes, so only
    files new since an earlier answer with alike types are read."""
    stores = (store, *others)
    answers = known.of(types)
    return not any(
        reaches_old_terms(stored.file.blob, stores, codec, answers, types)
        for stored in list_item_files(store, commit)
    )


def reaches_old_terms(
    blob: GitObjectId,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    types: TypeModel,
) -> bool:
    """Whether an item version needs a next version, or a version it pins does, however far
    down: what a run of it reads (AR-01's reachable references). A version none of `stores`
    holds, or that does not read as an item, counts as current; `known` caches by blob the
    answers read with these `types` (`KnownAnswers.of`), only answers that do not rest on
    such a version, since a wider set of stores may hold it."""
    return _reaches(blob, stores, codec, known, types) is True


def _reaches(
    blob: GitObjectId,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    types: TypeModel,
) -> bool | None:
    """`reaches_old_terms`, with `None` where the answer rests on a version `stores` lack."""
    cached = known.get(blob)
    if cached is not None:
        return cached
    content = next((found for found in (s.read_blob(blob) for s in stores) if found), None)
    answer = None if content is None else _answer(content, stores, codec, known, types)
    if answer is not None:
        known[blob] = answer
    return answer


def _answer(
    content: bytes,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    known: MutableMapping[GitObjectId, bool],
    types: TypeModel,
) -> bool | None:
    try:
        if needs_next_version(content, codec):
            return True
        pins = exact_pins(read_item_file(content).content, types)
    except DmwError:
        return False
    unknown = False
    for pin in pins:
        below = _reaches(pinned_version(pin), stores, codec, known, types)
        if below is True:
            return True
        unknown = unknown or below is None
    return None if unknown else False


def exact_pins(item: AnyItemContent, types: TypeModel) -> list[str]:
    """The exact versions the item depends on (`structured_references`), as a run does: not
    the versions it records it comes from (FR-WF-7). A library pin of a bindings artifact is a
    collection version, which the library closure follows."""
    if isinstance(item, OntologyModuleContent | ShapesContent):
        return []
    references = structured_references(item, {}, purpose=ReferencePurpose.RUN, types=types)
    return sorted({pin for _path, pin in references})


def pinned_version(pin: str) -> GitObjectId:
    return GitObjectId(pin.rsplit("@", 1)[1])


def needs_next_version(content: bytes, codec: ItemFileCodec) -> bool:
    """Whether an item file names a term outside 1.0.0 or keeps a leftover `inference`."""
    return bool(undeclared_process_terms(content, codec)) or has_leftover_inference(
        read_item_file(content).content
    )
