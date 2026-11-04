"""Whether a project's version of an item is one its seed wrote itself (F158 part 2c).

A load writes over items: its layers replace those whose content differs from the seed's
(`ExistingItemPolicy.REPLACE_CHANGED`), its history replays recorded change sets, and it
removes the items the seed retired. That is right for a version an earlier load wrote, and
wrong for one a person made on the server since: their edit would be lost. Every writer asks
here, and keeps and names a version that is not the seed's.

Whose version it is shows in its content alone, never in the title of the change set that made
it, which anyone can give (Sol r3 S6). A version is the seed's when its blob is that of a file
the seed shipped, or of the bytes the server stores for one (content's `stored_item_bytes`: RDF
items and examples are stored in canonical form). The files the seed shipped are its item files
now, those its history and saved runs record, and every earlier version of its item files in
the Git history of the checkout the loader runs from. The bindings are the seed's when they are
a shipped version but for their library pins, which the loader writes itself (`library_pins`).
A version made by a server whose canonical form has since changed counts as a person's: the
load keeps it and names it, never the other way round. A targeted seed's `replaces` names the
versions it was made to replace; they count as the seed's too, so one rule decides every load
(the core-pin coder and the orchestrator, 3 Nov).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ProjectBindings
from dmw.content.public.project import read_item_file, stored_item_bytes
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import jcs_text
from dmw.kernel.refs import VersionRef
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.git_commands import run_git
from dmw.seeding.process_seed import git_blob_id

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed, SeedLayer
    from dmw.seeding.saved_runs import ReplayedChangeSet

_ITEM_FILES: Final = ":(glob)**/items/**"
"""Where a seed's item files live in its folder, at any depth (`items/`, `rg-derived/items/`)."""


@final
class SeedVersions:
    """The versions a seed wrote: its files' blobs at once, their stored forms and bindings
    when a version is not one of those blobs (the first such question computes them), and
    those this load made that no file holds (`made`)."""

    __slots__ = ("_bindings", "_blobs", "_files", "_made", "_replaced", "_stored")

    def __init__(self, files: Iterable[bytes], *, replaced: Iterable[str] = ()) -> None:
        self._files = tuple(dict.fromkeys(files))
        self._replaced = frozenset(replaced)
        self._blobs = frozenset(git_blob_id(file) for file in self._files) | self._replaced
        self._stored: frozenset[str] | None = None
        self._bindings: frozenset[str] | None = None
        self._made: set[str] = set()

    @property
    def files(self) -> tuple[bytes, ...]:
        return self._files

    def wrote(self, api: DmwApiClient, reference: str) -> bool:
        """Whether the project's version `reference` is one the seed wrote."""
        version = str(VersionRef.parse(reference).version)
        if version in self._blobs or version in self._made or version in self._stored_blobs():
            return True
        if not self._shipped_bindings():  # no bindings shipped: nothing more to compare
            return False
        bindings = _bindings_but_pins(api.item_file(reference))
        return bindings is not None and bindings in self._shipped_bindings()

    def made(self, reference: str) -> None:
        """Count the version `reference` as the seed's: this load made it from the seed's
        files, as the pins make the bindings a project lacks (Sol r4 S8)."""
        self._made.add(str(VersionRef.parse(reference).version))

    def including(self, files: Iterable[bytes]) -> SeedVersions:
        """These versions with `files`; call it before the load writes anything."""
        return SeedVersions((*self._files, *files), replaced=self._replaced)

    def _stored_blobs(self) -> frozenset[str]:
        if self._stored is None:
            self._stored = frozenset(
                blob for file in self._files if (blob := _stored_blob(file)) is not None
            )
        return self._stored

    def _shipped_bindings(self) -> frozenset[str]:
        if self._bindings is None:
            self._bindings = frozenset(
                text for file in self._files if (text := _bindings_but_pins(file)) is not None
            )
        return self._bindings


def seed_versions(seed: ProcessSeed) -> SeedVersions:
    """What the seed wrote itself; its earlier files as `seed.shipped` gives them if set."""
    earlier = seed.shipped
    if earlier is None:
        earlier = () if seed.directory is None else tuple(_files_in_git(seed.directory))
    return SeedVersions(
        (*(item.content for item in seed.items), *_recorded(seed), *earlier),
        replaced=(version for layer in seed.layers for version in replaced_versions(layer)),
    )


def layer_versions(layer: SeedLayer) -> SeedVersions:
    """What a layer alone wrote: its files and the versions it replaces."""
    return SeedVersions((item.content for item in layer.items), replaced=replaced_versions(layer))


def replaced_versions(layer: SeedLayer) -> tuple[str, ...]:
    """The versions a targeted layer names in `replaces`; none for any other layer."""
    return tuple(version for version in (layer.replaces or {}).values() if version is not None)


def _recorded(seed: ProcessSeed) -> Iterator[bytes]:
    """The files the seed's history and saved runs record."""
    for run in (*seed.history, *seed.saved_runs):
        change_sets: tuple[ReplayedChangeSet, ...] = run.change_sets
        for change_set in change_sets:
            for items in (change_set.items, *(revision.items for revision in change_set.revisions)):
                yield from (item.file.encode() for item in items if item.file is not None)


def _stored_blob(file: bytes) -> str | None:
    """The blob the server stores for the item file `file`; `None` for a file it would not
    store now, such as one of an older format."""
    try:
        return git_blob_id(stored_item_bytes(file))
    except DmwError:
        return None


def _bindings_but_pins(file: bytes) -> str | None:
    """A bindings file without its library pins, as one text; `None` for any other file."""
    try:
        item = read_item_file(file)
    except DmwError:
        return None
    content = item.content
    if not isinstance(content, ArtifactContent) or content.schema_name != BINDINGS_SCHEMA:
        return None
    bindings = ProjectBindings.model_validate(content.content).model_copy(update={"libraries": {}})
    unpinned = content.model_copy(update={"content": bindings.model_dump(mode="json")})
    return jcs_text({"item_id": str(item.item_id), "content": unpinned.model_dump(mode="json")})


def _files_in_git(directory: Path) -> Iterator[bytes]:
    """Every version an item file under `directory` has had in the checkout's history; none
    outside a checkout or when Git cannot say."""
    log = _git(
        directory,
        "log",
        "--format=%x00%H",
        "--name-only",
        "--no-renames",
        "--no-relative",
        "--",
        _ITEM_FILES,
    )
    if log is None:
        return
    wanted: list[str] = []
    commit = ""
    for line in log.decode().splitlines():
        if line.startswith("\0"):
            commit = line[1:]
        elif line and commit:
            wanted.append(f"{commit}:{line}")
    checked = _git(directory, "cat-file", "--batch-check", stdin="\n".join(wanted) + "\n")
    if not wanted or checked is None:
        return
    blobs = {
        fields[0]
        for line in checked.decode().splitlines()
        if len(fields := line.split()) == 3 and fields[1] == "blob"
    }
    contents = _git(directory, "cat-file", "--batch", stdin="\n".join(sorted(blobs)) + "\n")
    if contents is not None:
        yield from _batch_contents(contents)


def _batch_contents(output: bytes) -> Iterator[bytes]:
    """The objects `git cat-file --batch` printed: `<id> blob <size>`, the bytes, a newline."""
    position = 0
    while position < len(output):
        end = output.index(b"\n", position)
        fields = output[position:end].split()
        size = int(fields[2])
        yield output[end + 1 : end + 1 + size]
        position = end + 1 + size + 1


def _git(directory: Path, *arguments: str, stdin: str | None = None) -> bytes | None:
    """Git's output (paths are from the repository root, as `cat-file` reads them); `None`
    if Git refuses or is absent."""
    try:
        return run_git(
            "-c",
            "core.quotePath=false",
            *arguments,
            directory=directory,
            standard_input=None if stdin is None else stdin.encode(),
        )
    except (OSError, SeedingFailedError):
        return None
