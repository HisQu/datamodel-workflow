"""What moving one project to the DMW process ontology 1.0.0 takes, read before anything is
written (V13, V21, AR-01). Pure over the stores it is given; synchronous, for a worker
thread.

A project is **current** when its latest content names no term outside the ontology and
every library version of its pinned closure is current too. A version deeper in the closure
counts for the library the project pins directly and reaches it through
(`reached_through`), so a failure anywhere in the closure is one of a direct pin. Otherwise
its preflight plans the edits of one system change:

- each item that names a release 2 term gets its next version in 1.0.0's terms
  (`rewrites.py`);
- each pinned library version that is not current moves to the library's latest, if that
  and its own closure are current; the project's pins of a library item at the pinned
  version move with it. No pin of a library the project reaches only indirectly is added;
- the cascade: every item pinning a version the change replaces pins the new one, until
  nothing changes (pins name exact blobs, so the order of versions is a DAG);
- the fingerprints are the store's own (`blob_id_of` over the codec's canonical bytes), the
  ones planning computes again.

What needs a curator's judgement holds the project instead (`ItemFinding`): a rewrite
judgement, a class in the project's model under one of release 2's value classes through
another class (`literal_type_extensions`, AR-05), a pin of an older version that names an
old term (moving it would change which version is pinned), and a pinned library that is
itself held.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import project_bindings_of
from dmw.content.process.definition_references import repinned, structured_references
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_contents import OntologyModuleContent, ShapesContent
from dmw.content.project.item_files import display_name, read_item_file
from dmw.content.project.project_repository import list_item_files
from dmw.content.rdf.terms import Iri
from dmw.content.services.process.project_libraries import read_bindings
from dmw.content.upgrades.process_ontology_1.rewrites import (
    Judgement,
    TermUse,
    has_leftover_inference,
    rewrite_item,
)
from dmw.content.upgrades.process_ontology_1.term_map import LITERAL_TYPES
from dmw.content.upgrades.undeclared_process_terms import undeclared_process_terms
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence

    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.project.project_repository import StoredItemFile
    from dmw.content.services.process.project_libraries import (
        LibraryVersion,
        OntologyModuleVersion,
    )
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef

_SUBCLASS_OF: Final = RDFS["subClassOf"].value
_LIBRARY_HELD: Final = (
    "A library this project pins is held for the DMW process ontology 1.0.0; it moves once "
    "the library's curators resolve it."
)
_OLDER_PIN: Final = (
    "Pins an older version that names release 2 terms. Pin its current version, or the "
    "version you mean, in 1.0.0's terms."
)
_INDIRECT_LITERAL: Final = (
    "Extends, through another class, a release 2 value class that 1.0.0 made an XML "
    "Schema datatype; decide whether it is a kind of thing or a value."
)


class UpgradeState(StrEnum):
    CURRENT = "current"
    """Names only 1.0.0's terms, and pins only current library versions."""
    UPGRADABLE = "upgradable"
    """One system change moves it; nothing needs judgement."""
    HELD = "held"
    """Something needs its curators' judgement first."""


@dataclass(frozen=True, slots=True)
class ItemFinding:
    """One item that needs judgement, and why."""

    location: ItemLocation
    name: str
    judgements: tuple[Judgement, ...]


@dataclass(frozen=True, slots=True)
class PinnedLibrary:
    """A library version the project pins, with the library's latest content."""

    project_id: ProjectId
    pinned: CollectionVersionRef
    latest: CollectionVersionRef
    store: VersionStore
    pinned_is_current: bool
    """The pinned version and every version of the project's closure reached through it."""
    latest_is_current: bool
    """The latest version and its own closure."""


def reached_through(
    pinned: Mapping[ProjectId, CollectionVersionRef],
    closure: Sequence[LibraryVersion],
    closures_of: Mapping[ProjectId, Sequence[LibraryVersion]],
) -> dict[ProjectId, tuple[CollectionVersionRef, ...]]:
    """Each version of a project's library closure (`library_closure`) the project does not
    pin itself, by the library it pins directly and reaches it through: each whose own
    closure (`closures_of`) holds that version, else each whose closure names that library.
    Every such version counts for at least one direct pin."""
    found: dict[ProjectId, list[CollectionVersionRef]] = {library: [] for library in pinned}
    for member in closure:
        if member.project_id in pinned:
            continue
        holding = [library for library in pinned if member in closures_of[library]] or [
            library
            for library in pinned
            if any(other.project_id == member.project_id for other in closures_of[library])
        ]
        for library in holding:
            found[library].append(member.version)
    return {library: tuple(versions) for library, versions in found.items()}


@dataclass(frozen=True, slots=True)
class ProjectPreflight:
    version: CollectionVersionRef
    """The project's latest content the preflight read."""
    state: UpgradeState
    edits: tuple[ReplaceItem, ...] = ()
    """The system change, if `UPGRADABLE`."""
    findings: tuple[ItemFinding, ...] = ()
    """What holds it, if `HELD`."""
    named_items: frozenset[ItemId] = frozenset()
    """The items that name old terms or need judgement: a change set that edits only these
    is the repair, which a held project still merges."""
    moves: Mapping[str, str] = field(default_factory=dict)
    """Each exact version the system change replaces → its next version, the libraries'
    included: what an open change set's pins move to."""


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
        for stored in _files(store, commit)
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
        pins = _pins_of(read_item_file(content).content)
    except DmwError:
        return False
    unknown = False
    for pin in pins:
        below = _reaches(_version_of(pin), stores, codec, known)
        if below is True:
            return True
        unknown = unknown or below is None
    return None if unknown else False


def _pins_of(item: AnyItemContent) -> list[str]:
    """The exact versions the item depends on (`structured_references`); a library pin of
    a bindings artifact is a collection version, which the library closure follows."""
    if isinstance(item, OntologyModuleContent | ShapesContent):
        return []
    fields = item.model_dump(mode="json", by_alias=True)
    return sorted({pin for _path, pin in structured_references(fields, {})})


def _version_of(pin: str) -> GitObjectId:
    return GitObjectId(pin.rsplit("@", 1)[1])


def needs_next_version(content: bytes, codec: ItemFileCodec) -> bool:
    """Whether an item file names a term outside 1.0.0 or keeps a leftover `inference`."""
    return bool(undeclared_process_terms(content, codec)) or has_leftover_inference(
        read_item_file(content).content
    )


@dataclass(slots=True)
class _Item:
    location: ItemLocation
    stored_blob: GitObjectId
    stored: bytes
    base: AnyItemContent
    """In 1.0.0's terms, before pins move."""
    final: AnyItemContent | None = None
    blob: GitObjectId | None = None


@dataclass(slots=True)
class _Findings:
    by_item: dict[ItemId, list[Judgement]] = field(default_factory=dict)

    def add(self, item_id: ItemId, judgement: Judgement) -> None:
        self.by_item.setdefault(item_id, []).append(judgement)


def preflight_project(  # noqa: PLR0913 - one project's reads, by keyword
    store: VersionStore,
    version: CollectionVersionRef,
    codec: ItemFileCodec,
    *,
    libraries: Sequence[PinnedLibrary],
    closure_stores: Sequence[VersionStore],
    closure_modules: Callable[[], Iterable[OntologyModuleVersion]],
    only: frozenset[ItemId] | None = None,
    moved: Mapping[str, str] | None = None,
) -> ProjectPreflight:
    """The preflight at `version`: a project's latest content, or with `only`, the items an
    open change set changed, at its head, after `moved` (the project's system change)
    replaced versions they may pin. `libraries` are the ones it pins directly;
    `closure_stores` hold the libraries it reaches through them, where a version its items
    pin may be. `closure_modules` reads the pinned model closure (`model_closure`), for
    classes extending release 2's value classes through other classes."""
    stored_files = _files(store, version.commit)
    contents = {stored.file.blob: _required(store, stored.file.blob) for stored in stored_files}
    rewritten = {
        stored.location.item_id
        for stored in stored_files
        if only is None or stored.location.item_id in only
    }
    stale = {
        stored.location.item_id
        for stored in stored_files
        if stored.location.item_id in rewritten
        and needs_next_version(contents[stored.file.blob], codec)
    }
    stale_libraries = [library for library in libraries if not library.pinned_is_current]
    stores = (store, *(library.store for library in libraries), *closure_stores)
    reached: dict[GitObjectId, bool] = {}
    pins_stale = any(
        reaches_old_terms(stored.file.blob, stores, codec, reached)
        for stored in stored_files
        if stored.location.item_id in rewritten and stored.location.item_id not in stale
    )
    if not stale and not stale_libraries and not moved and not pins_stale:
        return ProjectPreflight(version=version, state=UpgradeState.CURRENT)
    findings = _Findings()
    items: dict[ItemId, _Item] = {}
    for stored in stored_files:
        content = contents[stored.file.blob]
        item_id = stored.location.item_id
        rewrite = rewrite_item(content, codec) if item_id in rewritten else None
        for judgement in () if rewrite is None else rewrite.judgements:
            findings.add(item_id, judgement)
        items[item_id] = _Item(
            location=stored.location,
            stored_blob=stored.file.blob,
            stored=content,
            base=(rewrite and rewrite.content) or read_item_file(content).content,
        )
    if stale:
        for item_id, extended in literal_type_extensions(closure_modules(), codec).items():
            for class_iri in sorted(extended) if item_id in rewritten else ():
                findings.add(
                    item_id, Judgement(TermUse.CLASS_EXTENSION, class_iri, _INDIRECT_LITERAL)
                )
    bindings = read_bindings(store, version.commit)
    pins = {
        **(moved or {}),
        **_library_pin_moves(
            stale_libraries, None if bindings is None else bindings.reference.item_id, findings
        ),
    }
    _repin_to_fixpoint(items, rewritten, pins, store, codec)
    _judge_older_pins(items, rewritten, pins, stores=stores, codec=codec, findings=findings)
    named = frozenset(stale | set(findings.by_item))
    if findings.by_item:
        return ProjectPreflight(
            version=version,
            state=UpgradeState.HELD,
            findings=tuple(
                ItemFinding(
                    location=items[item_id].location,
                    name=display_name(items[item_id].location.kind, items[item_id].stored),
                    judgements=tuple(judgements),
                )
                for item_id, judgements in sorted(
                    findings.by_item.items(), key=lambda pair: str(pair[0])
                )
            ),
            named_items=named,
        )
    edits = tuple(
        ReplaceItem(item_id=item_id, content=item.final, based_on=item.stored_blob)
        for item_id, item in items.items()
        if item.final is not None and item.blob != item.stored_blob
    )
    if not edits:
        return ProjectPreflight(version=version, state=UpgradeState.CURRENT)
    return ProjectPreflight(
        version=version,
        state=UpgradeState.UPGRADABLE,
        edits=edits,
        named_items=named,
        moves=MappingProxyType(pins),
    )


def literal_type_extensions(
    modules: Iterable[OntologyModuleVersion], codec: ItemFileCodec
) -> dict[ItemId, frozenset[str]]:
    """The classes each module declares under one of release 2's value classes through
    another class of the closure, by module item. A class directly under one is the
    rewrite's judgement already."""
    parents: dict[str, set[str]] = {}
    declared_in: dict[str, set[ItemId]] = {}
    for module in modules:
        for triple in codec.rdf.parse(module.content).graph.triples:
            if (
                triple.predicate.value == _SUBCLASS_OF
                and isinstance(triple.subject, Iri)
                and isinstance(triple.object, Iri)
            ):
                parents.setdefault(triple.subject.value, set()).add(triple.object.value)
                declared_in.setdefault(triple.subject.value, set()).add(module.reference.item_id)
    reaching: dict[str, bool] = {}

    def reaches(class_iri: str, seen: frozenset[str]) -> bool:
        if class_iri in reaching:
            return reaching[class_iri]
        found = any(
            parent in LITERAL_TYPES or (parent not in seen and reaches(parent, seen | {parent}))
            for parent in parents.get(class_iri, ())
        )
        reaching[class_iri] = found
        return found

    extended: dict[ItemId, set[str]] = {}
    for class_iri, direct in parents.items():
        if not direct & LITERAL_TYPES and reaches(class_iri, frozenset({class_iri})):
            for item_id in declared_in[class_iri]:
                extended.setdefault(item_id, set()).add(class_iri)
    return {item_id: frozenset(classes) for item_id, classes in extended.items()}


def _library_pin_moves(
    stale: Sequence[PinnedLibrary], bindings: ItemId | None, findings: _Findings
) -> dict[str, str]:
    """Each stale library version → the library's latest, and each of its items at that
    version → its latest version there; a held library is a finding on the bindings."""
    moves: dict[str, str] = {}
    for library in stale:
        if not library.latest_is_current:
            if bindings is not None:
                findings.add(
                    bindings,
                    Judgement(TermUse.PIN, str(library.pinned), _LIBRARY_HELD),
                )
            continue
        moves[str(library.pinned)] = str(library.latest)
        latest = {
            stored.location.item_id: stored.file.blob
            for stored in _files(library.store, library.latest.commit)
        }
        for stored in _files(library.store, library.pinned.commit):
            now = latest.get(stored.location.item_id)
            if now is not None and now != stored.file.blob:
                moves[f"{stored.location.item_id}@{stored.file.blob}"] = (
                    f"{stored.location.item_id}@{now}"
                )
    return moves


def _repin_to_fixpoint(
    items: Mapping[ItemId, _Item],
    rewritten: frozenset[ItemId] | set[ItemId],
    pins: dict[str, str],
    store: VersionStore,
    codec: ItemFileCodec,
) -> None:
    """Every rewritten item's final content and blob: its base with every replaced
    version's pin moved, again until no blob changes. `pins` gains the project's own
    moves."""
    for _round in range(len(items) + 1):
        moved = False
        for item_id, item in items.items():
            if item_id not in rewritten:
                continue
            final = _with_pins(item.base, pins)
            if item.blob is None or final != item.final:
                item.final = final
                item.blob = store.blob_id_of(codec.serialise(item_id, final))
            blob = item.blob
            if blob != item.stored_blob:
                own = f"{item_id}@{item.stored_blob}"
                if pins.get(own) != f"{item_id}@{blob}":
                    pins[own] = f"{item_id}@{blob}"
                    moved = True
        if not moved:
            return
    message = "The pins of a project's items do not settle; a pin cycle is impossible."
    raise AssertionError(message)


def _with_pins(content: AnyItemContent, pins: Mapping[str, str]) -> AnyItemContent:
    """The item with what it depends on moved as `pins` maps it: its exact pins in structured
    fields (`repinned`, which `_pins_of` reads), and a bindings artifact's library versions
    through its schema. Prose, code and an artifact's own `content` stay as they are."""
    if isinstance(content, OntologyModuleContent | ShapesContent):
        return content
    if isinstance(content, ArtifactContent):
        content = _with_library_pins(content, pins)
    fields = content.model_dump(mode="json", by_alias=True)
    moved = repinned(fields, pins)
    return content if moved == fields else type(content).model_validate(moved)


def _with_library_pins(artifact: ArtifactContent, pins: Mapping[str, str]) -> ArtifactContent:
    bindings = project_bindings_of(artifact)
    if bindings is None:
        return artifact
    libraries = {
        library: pins.get(version, version) for library, version in bindings.libraries.items()
    }
    if libraries == bindings.libraries:
        return artifact
    moved = bindings.model_copy(update={"libraries": libraries})
    return artifact.model_copy(update={"content": moved.model_dump(mode="json")})


def _judge_older_pins(  # noqa: PLR0913 - the project, its libraries and the findings
    items: Mapping[ItemId, _Item],
    rewritten: frozenset[ItemId] | set[ItemId],
    pins: Mapping[str, str],
    *,
    stores: Sequence[VersionStore],
    codec: ItemFileCodec,
    findings: _Findings,
) -> None:
    """A pin no move covers, of a version that names an old term or pins one that does."""
    reached: dict[GitObjectId, bool] = {}
    for item_id, item in items.items():
        if (
            item_id not in rewritten
            or item.final is None
            or isinstance(item.final, OntologyModuleContent | ShapesContent)
        ):
            continue
        for pin in _pins_of(item.final):
            if pin in pins.values():
                continue
            blob = _version_of(pin)
            pinned_item = pin.split("@", 1)[0]
            target = next(
                (other for other in items.values() if str(other.location.item_id) == pinned_item),
                None,
            )
            if target is not None and target.stored_blob == blob:
                continue
            if reaches_old_terms(blob, stores, codec, reached):
                findings.add(item_id, Judgement(TermUse.PIN, pin, _OLDER_PIN))


def _files(store: VersionStore, commit: GitObjectId) -> list[StoredItemFile]:
    return list_item_files(store, commit)


def _required(store: VersionStore, blob: GitObjectId) -> bytes:
    content = store.read_blob(blob)
    if content is None:
        message = f"The blob {blob} of a listed item is missing."
        raise AssertionError(message)
    return content
