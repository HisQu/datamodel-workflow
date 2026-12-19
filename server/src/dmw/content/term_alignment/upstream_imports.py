"""Importing a newer upstream version of a project's pinned files (open work E3, built
provisionally 2026-11-26, awaiting Johannes; the pins are `upstream_modules.py`'s).

The person names a version in one line (`requested_version`), as `version_reference` reads
it: a repository link in any usual form, which may name a branch, tag or commit; a
repository and a branch, tag or commit; a branch, tag or commit of the pinned repository; or
nothing, which takes the repository and the branch or tag its pins follow. DMW reads each pinned
path at that version itself; `planned_import` then says what changes: the pinned items
(modules, guides, worked examples) whose source file changed, and the pins, which name the
new commit for every item of that repository, and the licence its files declare. An item of
another repository keeps its pin. An imported module's name loses the version number it says,
the file declares it (`upstream_items.imported_item`), as an edit of the change set the reviewer
sees.

Pure: the rules. Reading the files and storing the items are the callers'.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, NoReturn

from dmw.content.term_alignment.upstream_changes import NO_PIN_CHANGES, PinChanges
from dmw.content.term_alignment.upstream_items import unversioned
from dmw.content.term_alignment.upstream_modules import is_commit
from dmw.content.term_alignment.version_references import version_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import jcs_text
from dmw.kernel.remote_addresses import remote_identity, shown_remote

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping

    from pydantic import JsonValue

    from dmw.content.term_alignment.upstream_changes import AddedFile
    from dmw.content.term_alignment.upstream_modules import UpstreamModule, UpstreamModules


@dataclass(frozen=True, slots=True)
class RequestedVersion:
    repository: str
    """As the pins name it."""
    ref: str
    """A branch, tag or full commit."""


@dataclass(frozen=True, slots=True)
class PinnedRepository:
    repository: str
    """As its first pin writes it."""
    follows: str | None
    """The one branch or tag its pins follow; `None` for none, or several."""


@dataclass(frozen=True, slots=True)
class ModuleSource:
    """A pinned item's new source file: its text, as UTF-8 with LF line ends."""

    pin: UpstreamModule
    text: str


@dataclass(frozen=True, slots=True)
class PlannedImport:
    pins: UpstreamModules
    """Moved to the commit, without the retired items' pins; the added files' pins are the
    caller's to append, as only it makes their items."""
    changed: tuple[ModuleSource, ...]
    """The items whose source file changed, in the pins' order."""
    added: tuple[tuple[AddedFile, str], ...] = ()
    """Each file to pin anew with its text (`source_text`), in the order named."""


def requested_version(text: str, pins: UpstreamModules) -> RequestedVersion:
    """The version `text` names (`version_reference`), completed from the pins;
    `INVALID_VALUE` saying what is missing when it names too little or a repository no
    module is pinned to."""
    named = version_reference(text)
    repository = (
        _default_repository(pins)
        if named.repository is None
        else _pinned_repository(named.repository, pins)
    )
    return RequestedVersion(repository=repository, ref=named.ref or _followed_ref(pins, repository))


def pins_of(pins: UpstreamModules, repository: str) -> tuple[UpstreamModule, ...]:
    """The pins of `repository`, however each writes its address (`remote_identity`), in
    their order."""
    key = remote_identity(repository)
    return tuple(pin for pin in pins.modules if remote_identity(pin.repository) == key)


def pinned_paths(pins: UpstreamModules, repository: str) -> tuple[str, ...]:
    """The paths the pins read from `repository`, in their order."""
    return tuple(dict.fromkeys(pin.path for pin in pins_of(pins, repository)))


def source_text(raw: bytes, path: str) -> str:
    """A source file as the pins hash it: UTF-8 with CRLF and CR made LF."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        _refuse(f"{path} is not UTF-8 text.")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def planned_import(  # noqa: PLR0913 - one import's facts, by keyword
    pins: UpstreamModules,
    *,
    version: RequestedVersion,
    commit: str,
    files: Mapping[str, bytes],
    item_sha256: Callable[[UpstreamModule, str], str],
    licence_of: Callable[[UpstreamModule, str], str | None],
    changes: PinChanges = NO_PIN_CHANGES,
) -> PlannedImport:
    """The pins and changed modules after reading `files` of `version` at `commit`.
    `item_sha256` gives the stored item file's hash for a module's new source text, and
    `licence_of` the licence its file declares itself (`declared_licence`), if any. Every
    pin of the repository names `commit`; the `ref` it follows becomes the named branch or
    tag, and stays as it was for a named commit. Its `licence` becomes its file's, else the one
    licence the import's other files declare, else stays (`upstream_licences.py`). The retired
    items' pins go unread (`changes`); each added file is read too, and refused if a kept pin
    follows it already. `INVALID_VALUE` when the pins already name this version and nothing
    is added or retired."""
    follows = None if is_commit(version.ref) else version.ref
    retired = {str(item) for item in changes.retired}
    kept = pins.model_copy(
        update={"modules": tuple(pin for pin in pins.modules if pin.module not in retired)}
    )
    imported = pins_of(kept, version.repository)
    texts: dict[str, str] = {}
    for pin in imported:
        raw = files.get(pin.path)
        if raw is None:
            _refuse(f"{pin.path} is not in {shown_remote(version.repository)} at {version.ref}.")
        texts[pin.module] = source_text(raw, pin.path)
    declared = {pin.module: licence_of(pin, texts[pin.module]) for pin in imported}
    licences = {licence for licence in declared.values() if licence is not None}
    shared = next(iter(licences)) if len(licences) == 1 else None
    modules: list[UpstreamModule] = []
    changed: list[ModuleSource] = []
    for pin in kept.modules:
        if pin not in imported:
            modules.append(pin)
            continue
        text = texts[pin.module]
        digest = hashlib.sha256(text.encode()).hexdigest()
        licence = declared[pin.module] or shared or pin.licence
        moved = pin.model_copy(
            update={
                "commit": commit,
                "ref": follows or pin.ref,
                "sha256": digest,
                "licence": licence,
            }
        )
        if digest != pin.sha256:
            changed.append(ModuleSource(pin=moved, text=text))
            moved = moved.model_copy(update={"item_sha256": item_sha256(pin, text)})
        modules.append(moved)
    description = None if pins.description is None else unversioned(pins.description)
    updated = pins.model_copy(update={"modules": tuple(modules), "description": description})
    if updated.modules == pins.modules and not changes:
        _refuse(f"The pins already name {shown_remote(version.repository)} at {commit}.")
    followed = set(pinned_paths(kept, version.repository))
    added: list[tuple[AddedFile, str]] = []
    for file in changes.added:
        raw = files.get(file.path)
        if file.path in followed:
            _refuse(f"The pins follow {file.path} already: an import moves it.")
        if raw is None:
            _refuse(f"{file.path} is not in {shown_remote(version.repository)} at {version.ref}.")
        added.append((file, source_text(raw, file.path)))
    return PlannedImport(pins=updated, changed=tuple(changed), added=tuple(added))


def pinned_repositories(pins: UpstreamModules) -> tuple[PinnedRepository, ...]:
    """Each repository the pins name, however they write it (`remote_identity`), in their
    order, with the one branch or tag its pins follow: what a check for newer upstream
    versions reads, as an import that names no version would (`_followed_ref`)."""
    named = {remote_identity(pin.repository): pin.repository for pin in reversed(pins.modules)}
    repositories = []
    for repository in dict.fromkeys(named[remote_identity(pin.repository)] for pin in pins.modules):
        refs = _followed_refs(pins, repository)
        follows = next(iter(refs)) if len(refs) == 1 else None
        repositories.append(PinnedRepository(repository=repository, follows=follows))
    return tuple(repositories)


FOLLOW_KEY_PREFIX: Final = "upstream-follow:"
"""What every key an upstream import is proposed under starts with (`follow_key`)."""


def follow_key(
    pins: UpstreamModules,
    version: RequestedVersion,
    commit: str,
    changes: PinChanges = NO_PIN_CHANGES,
) -> str:
    """The key module B proposes `commit` of `version`'s repository under, shared by whoever
    asks (`ProjectChangeSetService.propose`'s `key_shared`, which no caller can set): one change
    set per repository and commit, however the pins write its address. A
    branch or tag the pins don't follow yet (`switches_ref`) is a change of its own, so the
    key names it too, and a change set of that commit made before does not stand for it. So
    does the repository's binding (`binding_of`; built provisionally 2026-12-03): a file
    bound to its item later proposes something no earlier change set of that commit held,
    while pins moved to other commits keep their key. Files added or items retired with it
    (`changes`) make it another change set too; an import without them keeps the key it had.
    Canonical JSON (RFC 8785), hashed whole, so no two bindings share a key whatever their
    paths hold."""
    identity: dict[str, JsonValue] = {
        "repository": remote_identity(version.repository),
        "ref": version.ref if switches_ref(pins, version) else None,
        "binding": [list(pair) for pair in binding_of(pins, version.repository)],
    }
    if changes:
        identity["changes"] = changes.key_part()
    digest = hashlib.sha256(jcs_text(identity).encode()).hexdigest()
    return f"{FOLLOW_KEY_PREFIX}{digest}:{commit}"


def legacy_follow_key(pins: UpstreamModules, version: RequestedVersion, commit: str) -> str:
    """The key the same proposal had before keys named the binding (until 3 Dec): the
    repository, a branch the pins switch to, and the commit. A proposal stored under it stands
    for the import only while its binding is the one asked for."""
    identity = remote_identity(version.repository)
    if switches_ref(pins, version):
        identity = f"{identity}\n{version.ref}"
    return f"{FOLLOW_KEY_PREFIX}{hashlib.sha256(identity.encode()).hexdigest()[:16]}:{commit}"


def binding_of(pins: UpstreamModules, repository: str) -> tuple[tuple[str, str], ...]:
    """Which item follows which path of `repository`, sorted: what one import proposes,
    whatever commits the pins name."""
    return tuple(sorted((pin.module, pin.path) for pin in pins_of(pins, repository)))


def switches_ref(pins: UpstreamModules, version: RequestedVersion) -> bool:
    """Whether `version` names a branch or tag that some pin of its repository does not
    follow yet, so importing it changes what they follow."""
    return not is_commit(version.ref) and any(
        pin.ref != version.ref for pin in pins_of(pins, version.repository)
    )


def is_current(pins: UpstreamModules, version: RequestedVersion, commit: str) -> bool:
    """Whether the pins of `version`'s repository name `commit` and follow its branch or tag
    already: nothing to propose."""
    return not switches_ref(pins, version) and all(
        pin.commit == commit for pin in pins_of(pins, version.repository)
    )


def lost_local_edits(
    pins: UpstreamModules,
    plan: PlannedImport,
    stored_sha256: Mapping[str, str],
    kept_beside_file: Collection[str] = (),
    *,
    given: Callable[[ModuleSource], str],
) -> tuple[str, ...]:
    """The modules, by item ID, whose stored item holds an edit made in DMW that the new
    upstream file lacks, so taking the file would drop it: a three-way check of the item
    as last imported (the old pin's `item_sha256`), as stored (`stored_sha256`) and as the
    new file gives the stored item (`given`: its file part replaced, nothing else). The
    planned pin's `item_sha256` is no measure here: it hashes what the import stores, with
    the import's own change beside the file (a module's name loses its version number,
    `unversioned`), which no stored item holds before it. A pin without `item_sha256` tells
    no edit apart, so its module counts as edited unless the new file gives the stored item
    exactly: nothing made in DMW is lost on a guess.
    A module in `kept_beside_file` loses nothing, whatever else a curator changed: its
    stored item is still the old file as an import writes it, and the import replaces that
    part only, keeping the rest, such as a shapes graph's header or an example's tags."""
    lost: list[str] = []
    for source in plan.changed:
        module = source.pin.module
        base = None if (old := pins.pin_of(module)) is None else old.item_sha256
        ours = stored_sha256.get(module)
        edited = (base is None or ours != base) and module not in kept_beside_file
        if edited and ours != given(source):
            lost.append(module)
    return tuple(lost)


def _pinned_repository(named: str, pins: UpstreamModules) -> str:
    """The repository `named` is, as its first pin writes it."""
    repository = next((pin.repository for pin in pins_of(pins, named)), None)
    if repository is None:
        _refuse(f"No module of the project is pinned to {shown_remote(named)}.")
    return repository


def _default_repository(pins: UpstreamModules) -> str:
    """The one repository the pins name, or else the one whose pins follow a branch or tag."""
    named = {remote_identity(pin.repository): pin.repository for pin in reversed(pins.modules)}
    following = {remote_identity(pin.repository) for pin in pins.modules if pin.ref}
    chosen = set(named) if len(named) == 1 else following
    if len(chosen) != 1:
        _refuse("The modules are pinned to several repositories: name one, by its link.")
    return named[chosen.pop()]


def _followed_ref(pins: UpstreamModules, repository: str) -> str:
    """The one branch or tag the repository's pins follow; a pin written before pins named
    one (`ref` unset) follows none and takes it at this import."""
    refs = _followed_refs(pins, repository)
    if len(refs) != 1:
        _refuse(
            f"The pins of {shown_remote(repository)} name no one branch or tag they follow: "
            "name the branch, tag or commit to import."
        )
    return next(iter(refs))


def _followed_refs(pins: UpstreamModules, repository: str) -> frozenset[str]:
    return frozenset(pin.ref for pin in pins_of(pins, repository) if pin.ref)


def _refuse(message: str) -> NoReturn:
    raise DmwError(ErrorCode.INVALID_VALUE, message, details={"field": "version"})
