"""The edits an import writes besides the changed items it moves: the new items of a skill
folder it adopts (`upstream_skills`), and the items it pins anew from added files, those it
retires and the corpus entries its new examples take as input (`upstream_changes`);
how the changed items take their new files
(`ImportedFiles`), and the modules it leaves as they are whose names still say a version;
and which items a curator changed only beside their file.
`UpstreamImports` proposes them as one change set."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import cache, partial
from typing import TYPE_CHECKING, Protocol, final

from pydantic import ValidationError

from dmw.content.project.edit_bodies import CreateItemBody, RemoveItemBody, ReplaceItemBody
from dmw.content.project.item_contents import OntologyModuleContent
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.term_alignment.upstream_changes import ADDED_INPUT, RETIRED_INPUT, RETIRED_KINDS
from dmw.content.term_alignment.upstream_imports import ModuleSource, RequestedVersion
from dmw.content.term_alignment.upstream_items import (
    EntryInput,
    derived_item_sha256,
    imported_item,
    new_pinned_item,
    unversioned,
)
from dmw.content.term_alignment.upstream_licences import declared_licence
from dmw.content.term_alignment.upstream_modules import UpstreamModule, is_commit
from dmw.content.term_alignment.upstream_skills import AdoptedSkill, adopted_skill
from dmw.content.term_alignment.version_references import version_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Mapping, Sequence

    from dmw.content.git_host.upstream_reads import UpstreamFiles, UpstreamReads
    from dmw.content.process.artifacts import StoredArtifact
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.rdf.terms import RdfTriple
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.term_alignment.upstream_changes import AddedFile, PinChanges
    from dmw.content.term_alignment.upstream_imports import PlannedImport
    from dmw.content.term_alignment.upstream_modules import UpstreamModules
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class ImportEdits:
    """What one import read and would write: the version and commit read, and the edits
    its change set holds."""

    version: RequestedVersion
    commit: str
    edits: Sequence[CreateItemBody | ReplaceItemBody | RemoveItemBody]


def retired_item(
    context: ContentContext, version: CollectionVersionRef, item_id: ItemId
) -> tuple[ProjectItemKind, VersionRef]:
    """The kind and version of an item to retire; `INVALID_VALUE` when the project holds no
    such item of a kind an import may remove (`RETIRED_KINDS`). Synchronous."""
    items = searched_modules(context, version)
    for kind in RETIRED_KINDS:
        reference = items.own_item((kind,), item_id)
        if reference is not None:
            return kind, reference
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        f"The project holds no item {item_id} an import may retire: a few-shot example, "
        "ontology module, shapes graph or derivation rule. A guide or a skill is retired "
        "through its lifecycle.",
        details={"field": RETIRED_INPUT, "item": str(item_id)},
    )


async def entry_inputs(
    corpora: CorpusService, changes: PinChanges, corpus: CollectionVersionRef | None
) -> dict[str, EntryInput]:
    """The corpus entry each added example names, by key, as its input; `INVALID_VALUE`
    naming the key when the Run's corpus lacks it, or when there is no corpus."""
    entries: dict[str, EntryInput] = {}
    for key in dict.fromkeys(file.entry for file in changes.added if file.entry):
        found = None if corpus is None else await corpora.find_document_by_key(corpus, key)
        if found is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The Run's corpus holds no entry {key} for an example's input.",
                details={"field": ADDED_INPUT, "entry": key},
            )
        entries[key] = EntryInput(text=found.document.text, source=str(found.reference))
    return entries


class StoredPinnedItem(Protocol):
    """A pinned item as a content version holds it."""

    @property
    def reference(self) -> VersionRef: ...
    @property
    def content(self) -> AnyItemContent: ...
    @property
    def stored_sha256(self) -> str:
        """Its stored file's, as a pin's `item_sha256` hashes it."""
        ...


@final
class ImportedFiles:
    """How an import's changed items take their new files: what each stores
    (`imported_item`, a module's name without a version number), the stored file's hash its
    pin names, the stored item as the new file gives it (`given`), and the licence a
    module's file declares (`declared_licence`).
    `items` are the pinned items by module,
    with their stored content. Each Turtle text is parsed once. Synchronous."""

    __slots__ = ("_item_files", "_items", "_triples")

    def __init__(
        self, item_files: ItemFileCodec, items: Mapping[str, tuple[ItemId, AnyItemContent]]
    ) -> None:
        self._item_files = item_files
        self._items = items
        self._triples = cache(self._parsed)

    def imported(self, module: str, text: str) -> AnyItemContent:
        content = self._items[module][1]
        return imported_item(module, content, text)

    def item_sha256(self, pin: UpstreamModule, text: str) -> str:
        item_id = self._items[pin.module][0]
        return hashlib.sha256(
            self._item_files.serialise(item_id, self.imported(pin.module, text))
        ).hexdigest()

    def given(self, source: ModuleSource) -> str:
        """The stored file's hash with only the file part from `source` (`derived_item_sha256`),
        the measure of an edit made in DMW that the new file lacks (`lost_local_edits`)."""
        item_id, content = self._items[source.pin.module]
        return derived_item_sha256(self._item_files, item_id, content, source.text)

    def renamed(
        self, plan: PlannedImport, stored: Mapping[str, StoredPinnedItem]
    ) -> tuple[list[ReplaceItemBody], tuple[UpstreamModule, ...]]:
        """Each module of `stored` whose file `plan` leaves as it is and whose name still says
        a version number: a name-only edit to `unversioned` (#284), and the plan's pins with
        the hash its pin then names, so the next import reads the rename as the import's own.
        A module edited in DMW since its import keeps its pin's hash: it is renamed, and stays
        an edit made in DMW (`edited_since_import`)."""
        changed = {source.pin.module for source in plan.changed}
        edits: list[ReplaceItemBody] = []
        rehashed: dict[str, str] = {}
        for module, item in stored.items():
            content = item.content
            if module in changed or not isinstance(content, OntologyModuleContent):
                continue
            if (name := unversioned(content.name)) == content.name:
                continue
            renamed = content.model_copy(update={"name": name})
            item_id, version = item.reference.item_id, str(item.reference.version)
            edits.append(
                ReplaceItemBody(
                    operation="replace", item_id=str(item_id), content=renamed, based_on=version
                )
            )
            pin = plan.pins.pin_of(module)
            if pin is not None and pin.item_sha256 == item.stored_sha256:
                serialised = self._item_files.serialise(item_id, renamed)
                rehashed[module] = hashlib.sha256(serialised).hexdigest()
        return edits, tuple(
            pin.model_copy(update={"item_sha256": rehashed[pin.module]})
            if pin.module in rehashed
            else pin
            for pin in plan.pins.modules
        )

    def licence_of(self, pin: UpstreamModule, text: str) -> str | None:
        if not isinstance(self._items[pin.module][1], OntologyModuleContent):
            return None
        return declared_licence(self._triples(text))

    def _parsed(self, turtle: str) -> tuple[RdfTriple, ...]:
        limit = self._item_files.rdf.limits.maximum_item_triples
        return self._item_files.rdf.syntax.parse_turtle(
            turtle.encode(), maximum_triples=limit
        ).triples


def added_items(
    item_files: ItemFileCodec,
    added: Sequence[tuple[AddedFile, str]],
    *,
    wanted: RequestedVersion,
    commit: str,
    entries: Mapping[str, EntryInput],
) -> tuple[list[CreateItemBody], list[UpstreamModule]]:
    """A new item for each added file and its text, and its pin, as an import writes one:
    the file's hash, the stored item's hash and the branch or tag the import names."""
    follows = None if is_commit(wanted.ref) else wanted.ref
    created: list[CreateItemBody] = []
    pins: list[UpstreamModule] = []
    for file, text in added:
        item_id = ItemId.generate()
        entry = None if file.entry is None else entries[file.entry]
        content = new_pinned_item(
            file.kind, file.path, text, repository=wanted.repository, entry=entry
        )
        stored = hashlib.sha256(item_files.serialise(item_id, content)).hexdigest()
        created.append(CreateItemBody(operation="create", item_id=str(item_id), content=content))
        pins.append(
            UpstreamModule(
                module=str(item_id),
                repository=wanted.repository,
                commit=commit,
                path=file.path,
                sha256=hashlib.sha256(text.encode()).hexdigest(),
                item_sha256=stored,
                ref=follows,
            )
        )
    return created, pins


def removals(retired: Sequence[tuple[ProjectItemKind, VersionRef]]) -> list[RemoveItemBody]:
    """The edits that remove the retired items at the versions the import read."""
    return [
        RemoveItemBody(
            operation="remove",
            kind=kind,
            item_id=str(reference.item_id),
            based_on=str(reference.version),
        )
        for kind, reference in retired
    ]


def adoption_edits(
    item_files: ItemFileCodec,
    bound: tuple[VersionRef, StoredArtifact, UpstreamModules],
    wanted: RequestedVersion,
    folder: str,
    read: UpstreamFiles,
) -> tuple[AdoptedSkill, list[CreateItemBody | ReplaceItemBody]]:
    """The adoption of `folder` (`adopted_skill`) and the edits that store it: its new items
    and the pins. Synchronous."""
    reference, artifact, pins = bound

    def item_sha256(item_id: str, content: AnyItemContent) -> str:
        return hashlib.sha256(item_files.serialise(ItemId.parse(item_id), content)).hexdigest()

    adopted = adopted_skill(
        pins,
        version=wanted,
        folder=folder,
        commit=read.commit,
        files=read.files,
        new_item_id=lambda: str(ItemId.generate()),
        item_sha256=item_sha256,
    )
    created: list[tuple[str, AnyItemContent]] = [
        (adopted.skill_id, adopted.skill),
        *adopted.references,
    ]
    edits: list[CreateItemBody | ReplaceItemBody] = [
        *(
            CreateItemBody(operation="create", item_id=item_id, content=content)
            for item_id, content in created
        ),
        ReplaceItemBody(
            operation="replace",
            item_id=str(reference.item_id),
            content=artifact.content.model_copy(
                update={"content": adopted.pins.model_dump(mode="json", exclude_none=True)}
            ),
            based_on=str(reference.version),
        ),
    ]
    return adopted, edits


def adopted_version(named: str) -> RequestedVersion:
    """The repository and branch, tag or commit a line names for an adoption, which no pin
    completes; `INVALID_VALUE` when it names either not."""
    reference = version_reference(named)
    if reference.repository is None or reference.ref is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Name the skill's repository and its branch, tag or commit, as a link or as the "
            "address followed by the branch.",
            details={"field": "version"},
        )
    return RequestedVersion(repository=reference.repository, ref=reference.ref)


@dataclass(frozen=True, slots=True)
class BesideFile:
    """Of the items a curator changed since their import, those changed only beside their
    file (`kept`), and those whose old file couldn't be read to tell (`unread`)."""

    kept: frozenset[str] = frozenset()
    unread: frozenset[str] = frozenset()


async def edited_beside_file(  # noqa: PLR0913 - one check, by keyword
    reads: UpstreamReads,
    item_files: ItemFileCodec,
    *,
    project_id: ProjectId,
    person: UserId | None,
    edited: Sequence[tuple[UpstreamModule, AnyItemContent, str]],
    stop: asyncio.Event | None = None,
) -> BesideFile:
    """Of the `edited` items (each pin, the stored content and its file's hash), those still
    holding their old pin's file as an import writes it, with only what the project owns
    changed beside it, such as a name, tags or a shapes graph's header: the old file, read
    at the old pin's commit and put into the stored item through the same codec, gives the
    stored file (`derived_item_sha256`). It needs no newer commit, so an import runs it
    before its own read, never inside one: a private repository's read holds its
    connection's lock while it keeps what it read. An item whose old file can't be read or
    taken counts as edited: nothing made in DMW is lost on a guess (`lost_local_edits`)."""
    groups: dict[tuple[str, str], list[tuple[UpstreamModule, AnyItemContent, str]]] = {}
    for item in edited:
        groups.setdefault((item[0].repository, item[0].commit), []).append(item)
    kept: set[str] = set()
    unread: set[str] = set()
    for (repository, commit), group in sorted(groups.items(), key=lambda pair: pair[0]):
        try:
            read = await reads.read(
                project_id=project_id,
                person=person,
                remote=repository,
                ref=commit,
                paths=tuple(pin.path for pin, _, _ in group),
                keep=_as_read,
                stop=stop,
            )
        except DmwError as error:
            if error.code is not ErrorCode.DEPENDENCY_UNAVAILABLE:
                raise
            unread.update(pin.module for pin, _, _ in group)  # the old commit is gone upstream
            continue
        for pin, content, stored_sha256 in group:
            raw = read.files.get(pin.path)
            try:
                text = None if raw is None else raw.decode("utf-8")
                derived = (
                    None
                    if text is None
                    else await in_worker_thread(
                        partial(
                            derived_item_sha256, item_files, ItemId.parse(pin.module), content, text
                        )
                    )
                )
            except (UnicodeDecodeError, DmwError, ValidationError):  # today's rules refuse it
                derived = None
            if derived is None:
                unread.add(pin.module)
            elif derived == stored_sha256:
                kept.add(pin.module)
    return BesideFile(kept=frozenset(kept), unread=frozenset(unread))


async def _as_read(read: UpstreamFiles) -> UpstreamFiles:
    return read


def edited_since_import(
    pins: Sequence[UpstreamModule], stored: Mapping[str, tuple[AnyItemContent, str]]
) -> tuple[tuple[UpstreamModule, AnyItemContent, str], ...]:
    """Of `pins`, each whose item (`stored`: its content and file hash) differs from the file
    its last import wrote, or whose pin can't tell (no `item_sha256`), with that content
    and hash: what an import looks at beside the file before it takes a newer one."""
    return tuple(
        (pin, *found)
        for pin in pins
        if (found := stored.get(pin.module)) is not None
        and (pin.item_sha256 is None or found[1] != pin.item_sha256)
    )


def unread_note(lost: Sequence[str], unread: frozenset[str]) -> str:
    """Why DMW couldn't tell an edit beside the file for any of `lost`, or nothing."""
    named = [module for module in lost if module in unread]
    if not named:
        return ""
    return (
        f" DMW couldn't read the file of {', '.join(named)} at the commit its pin names, or "
        "today's rules refuse it, so it couldn't tell whether only what DMW owns changed."
    )
