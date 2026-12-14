"""The library boundary, stage 1 (`server/seed/rg/library-move`): RG holds its own copies of
the DMW library's items that only RG uses, so it can run them as its own before the library
retires them (orchestrator, 14 Dec; Johannes, 30 Nov 13:47: "we don'T want slop lying around
confusing people").

Each copy is the library item's content under a new item ID, a step or Workflow `derived_from`
the exact library version it copies; nothing of RG's runs one of the originals any more; the
targeted seeds add the copies to a deployed RG project as new items and move the modelling
demo onto RG's prompt over the versions RG shipped, and touch nothing else.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.definitions import ReferencePurpose, structured_references
from dmw.content.public.process import core_types
from dmw.kernel.refs import VersionRef
from dmw.seeding import read_process_seed
from tests.seed.test_rg_seed import LIBRARY_DIRECTORY, RG_DERIVED_ITEMS, SEED_DIRECTORY

if TYPE_CHECKING:
    from dmw.seeding import ProcessSeed
    from dmw.seeding.process_seed import SeedItem

pytestmark = pytest.mark.xdist_group("rg_seed")

RG_ONLY: Final = {
    "01a15806-d722-75c5-a78e-28bb2699dcbe": "Build the annotation guideline",
    "01a15bda-5b8a-72f2-92e0-c51d3b1382e0": "Check trigger coverage (Workflow)",
    "01a15806-d722-75c5-a78e-28ba8305c95a": "Modelling mode: annotate and model",
    "01a23b3a-1ac8-747d-82cf-d9d0f97b986f": "Data modelling, proposed upstream",
    "01a15bda-2a58-75b8-a5bf-65c4904d276b": "Check trigger coverage (step)",
    "01a15806-d722-75c5-a78e-28b5c3d2a8e7": "Propose the model change (step)",
    "01a15806-d722-75c5-a78e-28c0aa64b7bf": "check_trigger_coverage",
    "01a15806-d722-75c5-a78e-28aded45cfe9": "Propose the model change (prompt)",
}
"""The library items whose content is RG's (library audit, 30 Nov: trigger matching, modelling
policy) and the one that nests them, by item ID; no project without RG's conventions can use
them. "Embed the corpus" and "Extraction: extract instance data" with their RG-shaped steps stay
the library's until it has generic versions (orchestrator, 14 Dec): RG keeps running those."""
DEMO_STEP: Final = "01a1a5c4-51fd-7235-90de-df0dd6bf33a2"
DEMO_WORKFLOW: Final = "01a1a349-8fbc-72d2-abd5-ec8efddce73d"
_VERSION: Final = re.compile(r"@[0-9a-f]{40}")


@pytest.fixture(scope="module")
def rg() -> ProcessSeed:
    return read_process_seed(SEED_DIRECTORY)


@pytest.fixture(scope="module")
def library() -> ProcessSeed:
    return read_process_seed(LIBRARY_DIRECTORY)


def _copies(rg: ProcessSeed, library: ProcessSeed) -> dict[str, SeedItem]:
    """RG's copy of each RG-only library item, by the library item's ID: a step or Workflow by
    its lineage, a tool or prompt by its kind and name."""
    originals = {str(item.file.item_id): item for item in library.items}
    copies: dict[str, SeedItem] = {}
    for item in rg.items:
        for reference in _lineage(item):
            source = str(VersionRef.parse(reference).item_id)
            if source in RG_ONLY:
                copies[source] = item
        if item.kind in {ProjectItemKind.TOOL, ProjectItemKind.PROMPT}:
            for source in RG_ONLY:
                original = originals[source]
                if original.kind is item.kind and original.file.content.name == (  # type: ignore[union-attr]
                    item.file.content.name  # type: ignore[union-attr]
                ):
                    copies[source] = item
    return copies


def _lineage(item: SeedItem) -> list[str]:
    """The versions a step or Workflow file says it is `derived_from`."""
    if item.kind not in {ProjectItemKind.STEP, ProjectItemKind.WORKFLOW}:
        return []
    return list(json.loads(item.content).get("derived_from") or [])


def _normalised(item: SeedItem, new_to_old: dict[str, str]) -> object:
    """The item's content with the copies' IDs read as the originals', without versions or
    lineage: what a copy must share with its original."""
    text = item.content.decode("utf-8")
    for new, old in new_to_old.items():
        text = text.replace(new, old)
    text = _VERSION.sub("", text)
    if item.kind in {ProjectItemKind.STEP, ProjectItemKind.WORKFLOW}:
        data = json.loads(text)
        data.pop("derived_from", None)
        return data
    return text


def test_rg_holds_one_copy_of_each_rg_only_item_with_the_librarys_content(
    rg: ProcessSeed, library: ProcessSeed
) -> None:
    originals = {str(item.file.item_id): item for item in library.items}
    copies = _copies(rg, library)
    assert sorted(copies) == sorted(RG_ONLY), "one copy each"
    assert len({str(copy.file.item_id) for copy in copies.values()}) == len(RG_ONLY)
    new_to_old = {str(copy.file.item_id): source for source, copy in copies.items()}
    for source, copy in copies.items():
        original = originals[source]
        assert copy.kind is original.kind, RG_ONLY[source]
        assert _normalised(copy, new_to_old) == _normalised(original, {}), RG_ONLY[source]
        if copy.kind in {ProjectItemKind.STEP, ProjectItemKind.WORKFLOW}:
            assert _lineage(copy) == [f"{source}@{original.blob}"], (
                f"{RG_ONLY[source]} names the exact library version it copies"
            )


def test_nothing_of_rgs_runs_a_library_original(rg: ProcessSeed) -> None:
    """RG's items and its demos pin RG's copies, so retiring the originals stops none of them."""
    demos = read_process_seed(RG_DERIVED_ITEMS.parent / "rg-library-move-demos")
    types = core_types()
    for item in (*rg.items, *(item for layer in demos.layers for item in layer.items)):
        pinned = {
            str(VersionRef.parse(reference).item_id)
            for _path, reference in structured_references(
                item.file.content, {}, purpose=ReferencePurpose.RUN, types=types
            )
        }
        assert not pinned & RG_ONLY.keys(), item.path.name


def test_the_move_seed_adds_the_copies_alone_and_the_demo_seed_moves_the_demo_alone(
    rg: ProcessSeed, library: ProcessSeed
) -> None:
    (layer,) = read_process_seed(SEED_DIRECTORY / "library-move").layers
    copies = {str(copy.file.item_id) for copy in _copies(rg, library).values()}
    assert {str(item.file.item_id) for item in layer.items} == copies
    assert layer.replaces == dict.fromkeys(copies), "each a new item, nothing replaced"

    (demos,) = read_process_seed(RG_DERIVED_ITEMS.parent / "rg-library-move-demos").layers
    assert demos.replaces is not None
    assert set(demos.replaces) == {DEMO_STEP, DEMO_WORKFLOW}
    for item in demos.items:
        replaced = demos.replaces[str(item.file.item_id)]
        assert replaced is not None, "over the version RG shipped"
        assert replaced != item.blob, "it moves the demo"
