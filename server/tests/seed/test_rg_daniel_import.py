"""Daniel's import into RG (`server/seed/rg/rg-derived/rg-daniel-import`): a targeted seed, over
the versions a project holds once `rg-stack-upgrade` loaded, that makes Daniel Motz's corrected
DMW runs RG's worked vitae, retires the earlier ones, and pins his extraction shapes, derivation
rules and extraction profile at one upstream commit, as the import would. Built provisionally,
awaiting acceptance (its README; Johannes, 9 Dec 16:40)."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_values import RoleItemSelector
from dmw.content.process.selectors import (
    FewShotExamplesSelector,
    RankedExamples,
    SubjectTextSelector,
)
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import StepContent
from dmw.content.project.item_contents import FewShotExampleContent, ShapesContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.term_alignment.upstream_items import upstream_example_tag
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.kernel.checks import InferenceMode
from dmw.seeding import read_process_seed
from dmw.threads.preparation.rendering import SUBJECT_CONTEXT_VERSION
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
PROFILE: Final = "01a22fd1-2344-7052-b2ba-9f2afab367d7"
PROFILE_SKILL: Final = "01a22cff-95df-7752-a465-42b6ad2cbc33"
VITAE_SKILL: Final = "01a1a362-d9a7-721c-b2c5-e7d70c2c49df"
BINDINGS: Final = "01a159cd-064d-702c-94da-f28cd0a4cc88"
LIBRARY_SIMILAR: Final = "01a159eb-e1b1-76d3-b59a-d054324eba18"
ROMAN: Final = {"II": 2, "III": 3, "V": 5, "VI": 6, "IX": 9}
VITAE_STEPS: Final = (
    "01a1a183-07d5-712c-83c5-d3fc2fb8093b",
    "01a22fb1-c128-7108-8e5f-a00c68d2a943",
    "01a1a5c4-51fd-7235-90de-df0dd6bf33a2",
)
EXTRACT_STEPS: Final = VITAE_STEPS[:2]
""""Extract instance data with Daniel's worked vitae (demo)" and "… with the extraction
profile": the steps that extract one entry."""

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
    """Johannes, 9 Dec 16:40: "deprecate the old examples"; the test data stay. The pool is
    the examples carrying the tag each import gives what it pins from Daniel's repository, so
    an example he pins later joins it."""
    tag = upstream_example_tag(DANIELS_REPOSITORY)
    retired = {item.item_id for item in read_process_seed(IMPORT).retired}
    examples = {
        item_id: item.file.content
        for item_id, item in (held | imported).items()
        if item_id not in retired and isinstance(item.file.content, FewShotExampleContent)
    }
    worked = sorted(e.name for e in examples.values() if e.expected_violations is None)
    tagged = sorted(e.name for e in examples.values() if tag in e.tags)

    assert all(isinstance(held[item_id].file.content, FewShotExampleContent) for item_id in retired)
    assert worked == [
        "RG II 07996: Henricus Doringehusen (Daniel's corrected DMW run)",
        "RG V 01099: Conradus Dingelstede (Daniel's corrected DMW run)",
        "RG V 01928: Fredericus Gresser, head and regest 9 (Daniel's corrected DMW run)",
    ]
    assert tagged == worked


def test_the_extract_steps_read_a_single_regest_after_its_vita_head(
    imported: dict[str, SeedItem],
) -> None:
    """#290: RG's extract steps read their subject with `subject_text` from the version that
    renders a unit after its context, so a Run on one regest also reads its vita's head."""
    for step_id in EXTRACT_STEPS:
        step = imported[step_id].file.content
        assert isinstance(step, StepContent)
        placeholder = step.definition.placeholders["document"]  # type: ignore[union-attr]
        assert isinstance(placeholder, SelectorSource), step.name
        assert isinstance(placeholder.selector, SubjectTextSelector), step.name
        assert placeholder.selector.version >= SUBJECT_CONTEXT_VERSION, step.name


def test_the_vitae_steps_take_the_two_closest_vitae_from_the_tagged_pool(
    imported: dict[str, SeedItem],
) -> None:
    """V-7's ranked path: each Workflow that runs a vitae step first runs "Select similar
    worked vitae", the library's "Select similar examples" with its eligible step narrowed to
    the pool's tag and its rank step keeping two, and the step takes those two."""
    tag = upstream_example_tag(DANIELS_REPOSITORY)
    for step_id in VITAE_STEPS:
        step = imported[step_id].file.content
        assert isinstance(step, StepContent)
        placeholder = step.definition.placeholders["examples"]  # type: ignore[union-attr]
        assert isinstance(placeholder, SelectorSource), step.name
        assert isinstance(placeholder.selector, FewShotExamplesSelector), step.name
        assert placeholder.selector.examples == RankedExamples(source="ranking", input="examples")
        assert placeholder.selector.maximum_examples == 2

    workflows = [
        item.file.content.model_dump(mode="json", by_alias=True)
        for item in imported.values()
        if item.file.content.item_kind is ProjectItemKind.WORKFLOW
    ]
    (similar,) = (w for w in workflows if w["name"] == "Select similar worked vitae")
    assert similar["derived_from"][0].startswith(f"{LIBRARY_SIMILAR}@")
    used = [w for w in workflows if any(step["key"] == "examples" for step in w["steps"])]
    assert len(used) == 3
    for workflow in used:
        (selection,) = (step for step in workflow["steps"] if step["key"] == "examples")
        item_id, version = selection["workflow"].split("@")
        assert imported[item_id].file.content.model_dump()["name"] == similar["name"]
        assert version == imported[item_id].blob, "the current version"
        bound = [
            step["input_bindings"]["examples"]
            for step in workflow["steps"]
            if str(step.get("step", "")).split("@")[0] in VITAE_STEPS
        ]
        assert bound == [{"from_step": "examples", "part": "examples"}], workflow["name"]

    steps = {
        step["key"]: imported[step["step"].split("@")[0]].file.content.model_dump(
            mode="json", by_alias=True
        )
        for step in similar["steps"]
    }
    eligible = steps["eligible"]["definition"]
    assert eligible["parameters"] == {"pool": "abox"}
    assert eligible["inputs"]["abox_examples"]["selector"]["scope"]["items"]["filter"] == {
        "tags": [tag]
    }
    assert steps["rank"]["definition"]["parameters"]["count"] == 2


def test_each_worked_vita_is_its_own_entrys_document_so_a_ranking_leaves_it_out(
    imported: dict[str, SeedItem],
) -> None:
    """A Run on one of the vitae's own entries never gets that vita as its example: a
    ranking leaves out a candidate whose source is the entry's document
    (`frozen_scopes/records.py`, `same_document`). So each vita names the document record of
    its own entry, and the record holds the corpus's text (the RG converter's). This seed
    loads no corpus, so a load maps the record onto the corpus RG holds on the server, by key
    and digest (`document_versions.py`; tests/seeding/test_targeted_seed_documents.py)."""
    records = json.loads((IMPORT / "document-records.json").read_text(encoding="utf-8"))
    key_of = {record["version"]: record["key"] for record in records["documents"]}
    for item in imported.values():
        example = item.file.content
        if (
            not isinstance(example, FewShotExampleContent)
            or example.expected_violations is not None
        ):
            continue
        volume, number = example.name.split(":")[0].removeprefix("RG ").split(" ")
        own_key = f"1{ROMAN[volume]:02d}{number}"
        assert example.source is not None
        assert key_of[example.source] == own_key, example.name


def test_the_extraction_profile_skill_reads_the_profile_rg_binds(
    imported: dict[str, SeedItem],
) -> None:
    """By role, so the skill reads the profile this seed writes and every version an import
    moves it to, never a version pinned before (his D-5)."""
    skill = imported[PROFILE_SKILL].file.content
    bindings = imported[BINDINGS].file.content
    assert isinstance(skill, SkillContent)
    assert isinstance(bindings, ArtifactContent)
    assert isinstance(bindings.content, dict)
    roles = bindings.content["roles"]
    assert isinstance(roles, dict)

    (bundled,) = (file for file in skill.files if isinstance(file, BundledArtifact))
    assert bundled.artifact == RoleItemSelector(role="extraction_profile")
    assert roles["extraction_profile"] == PROFILE
    assert PROFILE in imported


def test_each_worked_vita_reads_the_head_and_regests_its_run_quotes(
    imported: dict[str, SeedItem],
) -> None:
    for item in imported.values():
        example = item.file.content
        if (
            not isinstance(example, FewShotExampleContent)
            or example.expected_violations is not None
        ):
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
