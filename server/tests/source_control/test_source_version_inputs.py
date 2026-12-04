"""`source_version` tool inputs (P-6, M3-1): the frozen descriptor lets a receiver rebuild and
check the commit, and only selected files are served. Fictional data only."""

from __future__ import annotations

import base64
import hashlib
import shutil
from typing import TYPE_CHECKING

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.model import MirrorIn, Pusher
from dmw.content.git_host.source_versions import SourceVersionReads
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.threads.frozen_scopes.versions import (
    SourceTreeEntry,
    freeze_source_version,
    listing_line,
)
from tests.source_control.git_harness import GitHostHarness
from tests.source_control.live_git import git, new_local_repository

if TYPE_CHECKING:
    from pathlib import Path


pytestmark = pytest.mark.asyncio

MAINTAINER = Pusher(user_id=UserId.generate(), is_source_maintainer=True)
FILES = {
    ".github/ci.yml": b"fictional: true\n",
    "README.md": b"A fictional register.\n",
    "rg_json/rg1.json": b'{"10100001": {"header": {"text": "Fabelbach"}}}\n',
    "rg_json/rg2.json": b'{"20100001": {"header": {"text": "Sonstwo"}}}\n',
    "rg_xml/rg1.xml": b"<entry>never sent</entry>\n",
}


class _Content:
    """The part of the content module these functions use."""

    def __init__(self, reads: SourceVersionReads) -> None:
        self.source_versions = reads


def _tree_id(entries: list[SourceTreeEntry], prefix: str = "") -> str:
    """Git's tree ID rebuilt from the listing alone, as any receiver of the descriptor can."""
    names: dict[str, tuple[str, bytes]] = {}
    directories: dict[str, list[SourceTreeEntry]] = {}
    for entry in entries:
        rest = entry.path.removeprefix(prefix)
        head, separator, _tail = rest.partition("/")
        if separator:
            directories.setdefault(head, []).append(entry)
        else:
            names[head] = (entry.mode, bytes.fromhex(entry.blob))
    for name, inner in directories.items():
        names[name] = ("40000", bytes.fromhex(_tree_id(inner, f"{prefix}{name}/")))
    ordered = sorted(names, key=lambda name: name + "/" if names[name][0] == "40000" else name)
    body = b"".join(
        f"{names[name][0]} {name}".encode() + b"\0" + names[name][1] for name in ordered
    )
    return hashlib.sha1(f"tree {len(body)}\0".encode() + body, usedforsecurity=False).hexdigest()


async def _source(harness: GitHostHarness, tmp_path: Path) -> CollectionVersionRef:
    """A source mirrored from a real Git repository: DMW's own writes cannot make dotfiles."""
    if shutil.which("git") is None:
        pytest.skip("git is not on PATH")
    upstream = new_local_repository(tmp_path / "upstream")
    for path, content in FILES.items():
        (upstream / path).parent.mkdir(parents=True, exist_ok=True)
        (upstream / path).write_bytes(content)
    assert git("add", "-A", cwd=upstream).returncode == 0
    assert git("commit", "-q", "-m", "Fictional register", cwd=upstream).returncode == 0
    source = (
        await harness.host.create(
            project_id=ProjectId.generate(),
            kind=CollectionKind.SOURCE,
            name="Fictional register",
            actor=MAINTAINER.user_id,
        )
    ).collection_id
    await harness.host.configure_mirror(source, MirrorIn(str(upstream), ("main",), None))
    fetched = await harness.host.fetch_mirror(source)
    assert fetched is not None
    ((_branch, _old, commit),) = fetched.moved
    return CollectionVersionRef(collection_id=source, commit=commit)


async def test_the_descriptor_and_listing_rebuild_the_commit_exactly(tmp_path: Path) -> None:
    harness = GitHostHarness(tmp_path)
    version = await _source(harness, tmp_path)
    content = _Content(SourceVersionReads(harness.host, maximum_selected_bytes=10_000))

    frozen = await freeze_source_version(content, version, ["rg_json"])  # type: ignore[arg-type]
    tree = await content.source_versions.tree(version, frozen.paths)

    # The whole tree's listing, as the descriptor's digest covers it; B gives only four modes.
    entries = [
        SourceTreeEntry.model_validate(
            {
                "path": entry.path,
                "mode": entry.mode,
                "blob": str(entry.object_id),
                "size": entry.size,
            }
        )
        for entry in tree.entries
    ]
    assert [entry.path for entry in entries] == sorted(FILES, key=str.encode)
    assert frozen.entry_count == len(FILES)
    assert (frozen.selected_count, frozen.selected_bytes) == (
        2,
        len(FILES["rg_json/rg1.json"]) + len(FILES["rg_json/rg2.json"]),
    )
    listing = "".join(listing_line(entry) for entry in entries).encode()
    assert frozen.listing_digest == f"sha256:{hashlib.sha256(listing).hexdigest()}"
    assert _tree_id(entries) == frozen.tree
    body = base64.b64decode(frozen.commit_object)
    commit_id = hashlib.sha1(f"commit {len(body)}\0".encode() + body, usedforsecurity=False)
    assert commit_id.hexdigest() == frozen.commit == str(version.commit)
    assert body.startswith(f"tree {frozen.tree}\n".encode())


async def test_only_selected_files_are_served(tmp_path: Path) -> None:
    """Module B serves a frozen version's selected files only, whatever ID is asked for; the
    file sets read through it by path (`frozen_scopes/file_sets.py`)."""
    harness = GitHostHarness(tmp_path)
    version = await _source(harness, tmp_path)
    reads = SourceVersionReads(harness.host, maximum_selected_bytes=10_000)
    frozen = await freeze_source_version(_Content(reads), version, ["rg_json"])  # type: ignore[arg-type]
    store = harness.provider.open(version.collection_id)
    by_path = {entry.path: entry.object_id for entry in store.iter_tree_entries(version.commit)}

    served = await reads.blob(version, frozen.paths, by_path["rg_json/rg2.json"])

    assert served == FILES["rg_json/rg2.json"]
    for unselected in ("rg_xml/rg1.xml", ".github/ci.yml"):
        with pytest.raises(DmwError) as refused:
            await reads.blob(version, frozen.paths, by_path[unselected])
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_a_selection_must_name_something_and_fit_the_bound(tmp_path: Path) -> None:
    harness = GitHostHarness(tmp_path)
    version = await _source(harness, tmp_path)
    small = _Content(SourceVersionReads(harness.host, maximum_selected_bytes=10))
    roomy = _Content(SourceVersionReads(harness.host, maximum_selected_bytes=10_000))

    with pytest.raises(DmwError) as too_big:
        await freeze_source_version(small, version, ["rg_json"])  # type: ignore[arg-type]
    assert too_big.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    with pytest.raises(DmwError) as empty:
        await freeze_source_version(roomy, version, ["no_such_folder"])  # type: ignore[arg-type]
    assert empty.value.code is ErrorCode.INVALID_VALUE
    missing = CollectionVersionRef(
        collection_id=version.collection_id, commit=GitObjectId("1" * 40)
    )
    with pytest.raises(DmwError) as unknown:
        await freeze_source_version(roomy, missing, [])  # type: ignore[arg-type]
    assert unknown.value.code is ErrorCode.RESOURCE_NOT_FOUND
