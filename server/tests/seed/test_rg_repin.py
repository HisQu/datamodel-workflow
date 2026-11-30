"""RG's ontology repin (`server/seed/rg/rg-derived/rg-core-repin`) and its record in the RG
seed's history: the targeted seed moves the model alone, and a fresh load replays the repins a
curator acknowledged on live RG, so its `items/` layer has nothing left to acknowledge.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ArtifactContent
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA
from dmw.seeding import read_process_seed
from tests.seed.test_rg_seed import RG_DERIVED_ITEMS, SEED_DIRECTORY, upstream_modules

if TYPE_CHECKING:
    from dmw.seeding import ProcessSeed

# The RG seed's history is 2 MB of JSON: parse it once, on test_rg_seed's worker.
pytestmark = pytest.mark.xdist_group("rg_seed")


@pytest.fixture(scope="module")
def seed() -> ProcessSeed:
    """The RG seed as the loader reads it."""
    return read_process_seed(SEED_DIRECTORY)


def test_the_repin_seed_moves_the_model_alone(seed: ProcessSeed) -> None:
    """`rg-core-repin` brings a server's RG project to this seed, read from its own files, each
    item over a named version or new: every upstream module item and the pins artifact, so no
    module stays at an older pin (Johannes, 3 Nov 15:29)."""
    (pins,) = (
        item
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent)
        and item.file.content.schema_name == UPSTREAM_MODULES_SCHEMA
    )
    moved = [*upstream_modules(seed), pins]

    (layer,) = read_process_seed(RG_DERIVED_ITEMS.parent / "rg-core-repin").layers
    assert layer.replaces is not None
    assert {item.path.resolve(): item.content for item in layer.items} == {
        item.path.resolve(): item.content for item in moved
    }
    assert set(layer.replaces) == {str(item.file.item_id) for item in layer.items}


def test_the_history_brings_each_repinned_module_to_the_seeds_own_file(seed: ProcessSeed) -> None:
    """A repin a curator acknowledged on live RG (27 Nov) is in the history, which replays it
    with the recorded reason: its last file of each repinned item is the seed's own, merged, so
    a fresh load's `items/` layer changes no term and has no conflict the loader may not
    acknowledge."""
    last_recorded = {
        item.item_id: item.file if change_set.merged else None
        for history in seed.history
        for change_set in history.change_sets
        for item in change_set.items
    }
    (layer,) = read_process_seed(RG_DERIVED_ITEMS.parent / "rg-core-repin").layers
    assert layer.replaces is not None
    repinned = [item for item in layer.items if layer.replaces[str(item.file.item_id)] != item.blob]

    assert repinned, "the repin seed moves at least one item"
    for item in repinned:
        assert last_recorded.get(str(item.file.item_id)) == item.content.decode(), item.path.name


def test_each_recorded_repin_carries_its_own_merge_and_the_conflicts_it_acknowledged(
    seed: ProcessSeed,
) -> None:
    """A repin's record names the conflicts its merge acknowledged, which are all a replay may
    acknowledge again, and quotes that merge's own acknowledgement: no record borrows another
    merge's approval (history 06, live's 27 Nov repins)."""
    repins = [
        change_set
        for history in seed.history
        if history.exported_from.model_version == "live-repins"
        for change_set in history.change_sets
    ]
    acknowledging = [change_set for change_set in repins if change_set.acknowledged_conflicts]

    assert repins
    assert all(change_set.acknowledged_conflicts is not None for change_set in repins)
    assert acknowledging, "live's 0.10.1 and 0.11.0 repins acknowledged conflicts"
    quoted = [
        (change_set.merge_reason or "").partition("acknowledgement on live: ")[2]
        for change_set in acknowledging
    ]
    assert all(quoted)
    assert len(set(quoted)) == len(quoted)
