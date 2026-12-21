"""Spec (#284; checks.md: a module's name says no version): an import renames each module of the
imported repository whose file it leaves as it is and whose stored name still says a version
number, in the import's own change set, and its pin then names the renamed item, so the next
import sees no edit made in DMW. A name that says no number gets no edit. A module edited in DMW
is renamed and stays an edit: its pin keeps the hash it had, so the next import of a changed
file refuses to drop the edit (`local_edits`). Fictional; the upstream is a local repository."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import OntologyModuleContent, ReplaceItem, read_item_file
from dmw.content.public.reviews import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.kernel.errors import DmwError
from tests.content.process.test_project_libraries import merged
from tests.content.term_alignment.upstream_follow_support import (
    CHAPTER,
    FEAST,
    HEAD,
    PATH,
    _followed,
    _merge,
    _module,
    _pinned_project,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.ids import ItemId, ProjectId

pytestmark = pytest.mark.asyncio
VERSIONED = "Fictional core 0.11.0"


async def _imported_beside(
    content: ContentModule, upstream: GitUpstream, project: ProjectId
) -> dict[str, bytes]:
    """The import of an upstream commit that changes only a file no pin names, merged: the
    stored files it wrote, by item ID. The pinned module's file is left as it is."""
    upstream.commit("main", {"notes.md": b"Fictional notes.\n"})
    view = await _followed(content, project)
    assert view is not None
    written = {
        str(item.item_id): await content.project_content.item_file(item.new)
        for item in view.diff.items
        if item.new is not None
    }
    await _merge(content, view)
    return written


def _pinned_hash(written: dict[str, bytes], module: ItemId) -> str | None:
    (pins,) = (
        content
        for content in (read_item_file(file).content for file in written.values())
        if isinstance(content, ArtifactContent) and content.schema_name == UPSTREAM_MODULES_SCHEMA
    )
    pin = UpstreamModules.model_validate(pins.content).pin_of(str(module))
    assert pin is not None
    return pin.item_sha256


@pytest.mark.parametrize(("name", "renamed"), [(VERSIONED, "Fictional core"), ("Core:", None)])
async def test_an_import_renames_a_module_it_leaves_whose_name_says_a_version(
    content_module: ContentModule, tmp_path: Path, name: str, renamed: str | None
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream, name=name)

    written = await _imported_beside(content_module, upstream, project)

    if renamed is None:
        assert str(module) not in written, "a name that says no number gets no edit"
        return
    stored = read_item_file(written[str(module)]).content
    assert isinstance(stored, OntologyModuleContent)
    assert stored.name == renamed
    assert _pinned_hash(written, module) == hashlib.sha256(written[str(module)]).hexdigest()


async def test_a_module_edited_in_dmw_is_renamed_and_stays_an_edit(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream, name=VERSIONED)
    pins = await content_module.term_alignments.upstream_pins(
        await content_module.project_content.latest_version(project)
    )
    imported = pins.pin_of(str(module)) if pins is not None else None
    assert imported is not None
    await merged(content_module, project, [ReplaceItem(module, _module(HEAD + CHAPTER, VERSIONED))])

    written = await _imported_beside(content_module, upstream, project)
    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    with pytest.raises(DmwError) as refused:
        await _followed(content_module, project)

    stored = read_item_file(written[str(module)]).content
    assert isinstance(stored, OntologyModuleContent)
    assert stored.name == "Fictional core"
    assert "Chapter" in stored.turtle, "the edit made in DMW is kept"
    assert _pinned_hash(written, module) == imported.item_sha256, "its pin keeps the import's hash"
    assert (refused.value.details or {}).get("rule") == "local_edits", "and stays an edit"
