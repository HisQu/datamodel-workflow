"""Daniel's import into RG (`server/seed/rg/rg-derived/rg-daniel-import`): a targeted seed, over
the versions a project holds once `rg-stack-upgrade` loaded, that makes Daniel Motz's corrected
DMW runs RG's worked vitae, retires the earlier ones, and pins his extraction shapes, derivation
rules and extraction profile at one upstream commit, as the import would. Built provisionally,
awaiting acceptance (its README; Johannes, 9 Dec 16:40)."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.skills import SkillContent
from dmw.content.project.item_contents import FewShotExampleContent, ShapesContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.kernel.checks import InferenceMode
from dmw.seeding import read_process_seed
from tests.seed.test_rg_seed import DANIELS_REPOSITORY, RG_DERIVED_ITEMS, SEED_DIRECTORY

if TYPE_CHECKING:
    from dmw.seeding.process_seed import SeedItem

IMPORT: Final = RG_DERIVED_ITEMS.parent / "rg-daniel-import"
HELD_BEFORE: Final = (
    SEED_DIRECTORY,
    RG_DERIVED_ITEMS.parent / "rg-demo-examples",
    RG_DERIVED_ITEMS.parent / "rg-stack-upgrade",
)
C4O_CONTENT: Final = pyoxigraph.NamedNode("http://purl.org/spar/c4o/hasContent")
STATUS_IS_DERIVED: Final = "https://hisqu.de/shapes/extraction#StatusIsDerived"

# The RG seed's history is 2 MB of JSON: parse it once, on test_rg_seed's worker.
pytestmark = pytest.mark.xdist_group("rg_seed")


@pytest.fixture(scope="module")
def held() -> dict[str, SeedItem]:
    """Each item as a project holds it after `rg-stack-upgrade`, by ID."""
    items: dict[str, SeedItem] = {}
    for folder in HELD_BEFORE:
        seed = read_process_seed(folder)
        items |= {str(item.file.item_id): item for item in seed.items}
        for retired in seed.retired:
            items.pop(retired.item_id, None)
    return items


@pytest.fixture(scope="module")
def imported() -> dict[str, SeedItem]:
    return {str(item.file.item_id): item for item in read_process_seed(IMPORT).items}


def test_it_moves_items_only_over_the_versions_a_project_holds_after_the_stack_upgrade(
    held: dict[str, SeedItem], imported: dict[str, SeedItem]
) -> None:
    """A load refuses before writing where a curator changed one of them (targeted_seed.py);
    new items are named without a version."""
    (layer,) = read_process_seed(IMPORT).layers
    assert layer.replaces is not None
    assert set(layer.replaces) == set(imported)
    for item_id, version in layer.replaces.items():
        assert version == (held[item_id].blob if item_id in held else None), item_id


def test_the_earlier_worked_vitae_retire_and_the_corrected_runs_are_the_pool(
    held: dict[str, SeedItem], imported: dict[str, SeedItem]
) -> None:
    """Johannes, 9 Dec 16:40: "deprecate the old examples"; the test data stay."""
    retired = {item.item_id for item in read_process_seed(IMPORT).retired}
    examples = {
        item_id: item.file.content
        for item_id, item in (held | imported).items()
        if item_id not in retired and isinstance(item.file.content, FewShotExampleContent)
    }
    worked = sorted(e.name for e in examples.values() if e.expected_violations is None)
    vitae = imported["01a1a362-d9a7-721c-b2c5-e7d70c2c49df"].file.content

    assert all(isinstance(held[item_id].file.content, FewShotExampleContent) for item_id in retired)
    assert worked == [
        "RG II 07996: Henricus Doringehusen (Daniel's corrected DMW run)",
        "RG V 01099: Conradus Dingelstede (Daniel's corrected DMW run)",
        "RG V 01928: Fredericus Gresser, head and regest 9 (Daniel's corrected DMW run)",
    ]
    assert isinstance(vitae, SkillContent)
    assert all(name.removesuffix(" (Daniel's corrected DMW run)") in vitae.body for name in worked)


def test_each_worked_vita_reads_the_head_and_regests_its_run_quotes(
    imported: dict[str, SeedItem],
) -> None:
    for item in imported.values():
        example = item.file.content
        if not isinstance(example, FewShotExampleContent):
            continue
        store = pyoxigraph.Store()
        store.load(example.output_turtle.encode(), format=pyoxigraph.RdfFormat.TURTLE)
        quoted = {
            quad.object.value
            for quad in store.quads_for_pattern(None, C4O_CONTENT, None)
            if isinstance(quad.object, pyoxigraph.Literal)
        }
        lines = set(example.input_text.split("\n"))
        assert lines <= quoted, example.name
        assert all(text in example.input_text for text in quoted), example.name


def test_the_pins_follow_daniels_files_at_one_commit_with_each_stored_items_hash(
    imported: dict[str, SeedItem], held: dict[str, SeedItem]
) -> None:
    """So the next import moves every one of them, and its lost-local-edits check reads them."""
    (pins_item,) = (
        item.file.content
        for item in imported.values()
        if isinstance(item.file.content, ArtifactContent)
        and item.file.content.schema_name == UPSTREAM_MODULES_SCHEMA
    )
    pins = UpstreamModules.model_validate(pins_item.content)
    daniels = [pin for pin in pins.modules if pin.repository == DANIELS_REPOSITORY]
    stored = {item_id: item.content for item_id, item in (held | imported).items()}
    kinds = {(held | imported)[pin.module].file.content.item_kind for pin in daniels}

    assert len({pin.commit for pin in daniels}) == 1
    assert all(hashlib.sha256(stored[p.module]).hexdigest() == p.item_sha256 for p in daniels)
    assert kinds == {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.DERIVATION_RULE,
        ProjectItemKind.ARTIFACT,
    }


def test_the_extraction_shapes_see_the_closure_and_judge_the_status_as_recorded(
    imported: dict[str, SeedItem],
) -> None:
    """Daniel's D-9: his shapes need OWL 2 RL; es:StatusIsDerived reads the data as written
    (checks.md DR-3)."""
    (shapes,) = (
        i.file.content for i in imported.values() if isinstance(i.file.content, ShapesContent)
    )
    assert shapes.inference is InferenceMode.OWL_2_RL
    assert shapes.recorded_shapes == (STATUS_IS_DERIVED,)


def test_rgs_conventions_ask_for_nothing_the_extraction_shapes_refuse(
    imported: dict[str, SeedItem],
) -> None:
    """A run that follows the conventions must pass es:StatusIsDerived (no recorded status)
    and es:ClaimSlotIsMention (a claim names mentions): the profile's rules 2.17 and 5.10."""
    conventions = imported["01a15806-d722-75c5-a78e-28c8d9a4f8ba"].file.content
    assert isinstance(conventions, ArtifactContent)
    text = str(conventions.content)
    assert "Write no `fcx:hasStatus`" in text
    assert "fcx:hasStatus fcx:candidate" not in text
    assert "the mention it is read from" in text
