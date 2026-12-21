"""Spec (`--replace-seeded`, `ExistingItemPolicy.REPLACE_SEEDED`): a repeatable seed update
replaces existing items whose canonical content differs from the seed only if a seed load made
their current version, keeping load-time library pins and draft hashes untouched; any differing
item edited outside a seed load stops the run before any write; missing projects are never
created; and `pin_drafts` refreshes stale draft hashes after a loader update. Pure: API
stand-ins and fictional items only."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast, override

import pytest

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent
from dmw.content.public.project import (
    OxigraphRdfSyntax,
    RdfItemCodec,
    RdfItemLimits,
    read_item_file,
)
from dmw.content.public.reviews import UPSTREAM_MODULES_SCHEMA, UpstreamModules
from dmw.content.term_alignment.upstream_imports import (
    ModuleSource,
    PlannedImport,
    lost_local_edits,
)
from dmw.kernel.config import load_settings
from dmw.kernel.ids import CollectionId
from dmw.kernel.json_forms import compact_json_text, readable_json_bytes
from dmw.seeding import (
    DmwApiClient,
    ExistingItemPolicy,
    SeedingFailedError,
    process_seeding,
    read_process_seed,
    seed_processes,
)
from dmw.seeding.api_client import (
    ChangeSetSummary,
    ItemMadeBy,
    ItemVersionOrigin,
    ProjectContentSummary,
    ProjectSummary,
)
from dmw.seeding.command import main as command_main
from dmw.seeding.draft_pins import pin_drafts, pins_binding
from dmw.seeding.item_replacement import replacement_for
from dmw.seeding.process_seed import git_blob_id

if TYPE_CHECKING:
    from dmw.seeding import ProcessSeed

PROJECT: Final = "01a18638-0000-7000-8000-000000000000"
LIBRARY_ID: Final = "01a18638-0000-7000-8000-000000000099"
COMMIT: Final = "c" * 40
LOADER_CS: Final = "loader-cs"
CURATOR_CS: Final = "curator-cs"
MODULE_ID: Final = "01a1a1dd-0000-7000-8000-000000000010"
SHAPES_ID: Final = "01a1a1dd-0000-7000-8000-000000000011"
BINDINGS_ID: Final = "01a1a1dd-0000-7000-8000-000000000012"
PINS_ID: Final = "01a1a1dd-0000-7000-8000-000000000013"
ADDED_ID: Final = "01a1a1dd-0000-7000-8000-000000000014"
SEED_ONTOLOGY: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
PROCESS_DRAFT: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
TERMS_DRAFT: Final = "01a1812f-c444-7725-a8a7-438d52a62dd8"
ONTOLOGY_PINS: Final = "01a25845-275d-7201-a033-e0003365f2f8"
ONTOLOGY_BINDINGS: Final = "01a18133-0fa7-74d5-8adb-33191a40d0a9"


def _rdf_codec() -> RdfItemCodec:
    settings = load_settings(local_configuration_file=None).content
    return RdfItemCodec(
        syntax=OxigraphRdfSyntax(),
        limits=RdfItemLimits(
            maximum_item_bytes=settings.maximum_item_bytes,
            maximum_item_triples=settings.maximum_item_triples,
        ),
    )


def _module(item_id: str, term: str, *, comment: str = "") -> bytes:
    extra = f"# {comment}\n" if comment else ""
    return (
        f"# dmw-ontology-module/1\n# item_id: {item_id}\n# name: Fictional module\n\n"
        f"{extra}@prefix owl: <http://www.w3.org/2002/07/owl#> .\n\n"
        f"<https://example.invalid/{term}> a owl:Class .\n"
    ).encode()


def _shapes(item_id: str, target: str) -> bytes:
    return (
        f"# dmw-shapes/1\n# item_id: {item_id}\n# name: Fictional shapes\n# inference: none\n\n"
        "@prefix sh: <http://www.w3.org/ns/shacl#> .\n\n"
        f"<https://example.invalid/S> a sh:NodeShape ; "
        f"sh:targetClass <https://example.invalid/{target}> .\n"
    ).encode()


def _bindings(item_id: str, libraries: dict[str, str]) -> bytes:
    body = {
        "format": "dmw-artifact/1",
        "item_id": item_id,
        "name": "Fictional bindings",
        "description": "Fictional.",
        "media_type": "application/json",
        "schema": BINDINGS_SCHEMA,
        "derived_from": [],
        "content": {"libraries": libraries, "module": "project", "roles": {}},
    }
    return readable_json_bytes(body)


def _upstream_pins(item_id: str, item_sha256: str | None) -> bytes:
    module: dict[str, object] = {
        "commit": "a" * 40,
        "module": MODULE_ID,
        "path": "fictional.ttl",
        "ref": "main",
        "repository": "https://example.invalid/repo",
        "sha256": "0" * 64,
    }
    if item_sha256 is not None:
        module["item_sha256"] = item_sha256
    body = {
        "format": "dmw-artifact/1",
        "item_id": item_id,
        "name": "Fictional pins",
        "description": "Fictional.",
        "media_type": "application/json",
        "schema": UPSTREAM_MODULES_SCHEMA,
        "derived_from": [],
        "content": {"modules": [module]},
    }
    return readable_json_bytes(body)


def _seed_folder(tmp_path: Path, *, term: str = "NewTerm") -> Path:
    seed = tmp_path / "fictional-seed"
    (seed / "items" / "ontology-modules").mkdir(parents=True)
    (seed / "items" / "shapes").mkdir(parents=True)
    (seed / "items" / "artifacts").mkdir(parents=True)
    (seed / "items" / "ontology-modules" / "mod.ttl").write_bytes(
        _module(MODULE_ID, term, comment="non-canonical seed comment")
    )
    (seed / "items" / "shapes" / "s.ttl").write_bytes(_shapes(SHAPES_ID, "UnchangedTarget"))
    (seed / "items" / "artifacts" / "bindings.json").write_bytes(_bindings(BINDINGS_ID, {}))
    (seed / "items" / "artifacts" / "pins.json").write_bytes(_upstream_pins(PINS_ID, None))
    (seed / "items" / "ontology-modules" / "added.ttl").write_bytes(_module(ADDED_ID, "AddedTerm"))
    return seed


class _ReadOnlyApi:
    """API stand-in that fails on any write method."""

    def __init__(
        self,
        files: dict[str, bytes],
        made_by: dict[str, str],
        projects: list[ProjectSummary] | None = None,
    ) -> None:
        self._files = files
        self._made_by = made_by
        self._projects = (
            projects if projects is not None else [ProjectSummary(id=PROJECT, name="Fictional")]
        )

    def projects(self) -> list[ProjectSummary]:
        return self._projects

    def change_sets(self, project_id: str, *, state: str) -> list[ChangeSetSummary]:
        assert project_id == PROJECT
        if state != "merged":
            return []
        return [
            ChangeSetSummary(
                change_set_id=LOADER_CS, title="Seed fictional: items", state="merged"
            ),
            ChangeSetSummary(change_set_id=CURATOR_CS, title="Curator edit", state="merged"),
        ]

    def project_content(self, project_id: str) -> ProjectContentSummary:
        assert project_id == PROJECT
        return ProjectContentSummary(latest_version=f"{CollectionId.generate()}@{COMMIT}")

    def item_reference(self, project_id: str, item_id: str) -> str | None:
        assert project_id == PROJECT
        content = self._files.get(item_id)
        return None if content is None else f"{item_id}@{git_blob_id(content)}"

    def item_file(self, reference: str) -> bytes:
        return self._files[reference.split("@", maxsplit=1)[0]]

    def item_origins(self, project_id: str, item_id: str, version: str) -> list[ItemVersionOrigin]:
        assert (project_id, version) == (PROJECT, COMMIT)
        cs_id = self._made_by[item_id]
        return [
            ItemVersionOrigin(
                reference=str(self.item_reference(project_id, item_id)),
                introduced_in=f"collection@{COMMIT}",
                made_by=ItemMadeBy(
                    change_set_id=cs_id, thread=None, workflow=None, origin_entries=[]
                ),
            )
        ]

    def __getattr__(self, name: str) -> object:
        message = f"unexpected write or extra call: {name}"
        raise AssertionError(message)


def _canonical(raw: bytes) -> bytes:
    parsed = read_item_file(raw)
    return _rdf_codec().serialise(parsed.item_id, parsed.content).content  # type: ignore[arg-type]


def test_replace_seeded_plans_only_differing_items_and_skips_canonical_and_managed_matches(
    tmp_path: Path,
) -> None:
    seed: ProcessSeed = read_process_seed(
        _seed_folder(tmp_path, term="NewTerm"), replace_seeded=True
    )
    assert seed.layers[0].existing_items is ExistingItemPolicy.REPLACE_SEEDED

    files = {
        MODULE_ID: _canonical(_module(MODULE_ID, "OldTerm")),
        SHAPES_ID: _canonical(_shapes(SHAPES_ID, "UnchangedTarget")),
        BINDINGS_ID: _bindings(BINDINGS_ID, {LIBRARY_ID: f"{CollectionId.generate()}@{'b' * 40}"}),
        PINS_ID: _upstream_pins(PINS_ID, "f" * 64),
    }
    made_by = {
        MODULE_ID: LOADER_CS,
        SHAPES_ID: CURATOR_CS,  # unchanged canonically, so not replaced and not flagged
        BINDINGS_ID: CURATOR_CS,  # differs only in library pin, so not replaced and not flagged
        PINS_ID: CURATOR_CS,  # differs only in item_sha256, so not replaced and not flagged
    }
    api = cast("DmwApiClient", _ReadOnlyApi(files, made_by))

    planned = process_seeding._layer_edits(api, PROJECT, seed.layers[0])  # noqa: SLF001

    assert (planned.added, planned.replaced) == (1, 1)
    assert {(e["operation"], e["item_id"]) for e in planned.edits if isinstance(e, dict)} == {
        ("create", ADDED_ID),
        ("replace", MODULE_ID),
    }


def test_replace_seeded_refuses_before_writing_when_a_differing_item_was_edited_by_a_curator(
    tmp_path: Path,
) -> None:
    seed = read_process_seed(_seed_folder(tmp_path, term="NewTerm"), replace_seeded=True)
    files = {
        MODULE_ID: _canonical(_module(MODULE_ID, "CuratorTerm")),
        SHAPES_ID: _canonical(_shapes(SHAPES_ID, "UnchangedTarget")),
        BINDINGS_ID: _bindings(BINDINGS_ID, {LIBRARY_ID: f"{CollectionId.generate()}@{'b' * 40}"}),
        PINS_ID: _upstream_pins(PINS_ID, "f" * 64),
    }
    api = cast("DmwApiClient", _ReadOnlyApi(files, {MODULE_ID: CURATOR_CS}))

    with pytest.raises(
        SeedingFailedError, match=rf"edited outside a seed load.*mod\.ttl is at {MODULE_ID}@"
    ):
        seed_processes(api, seed, project_name="Fictional", user=None, project_id=PROJECT)  # type: ignore[arg-type]


def test_replace_seeded_never_creates_a_missing_project(tmp_path: Path) -> None:
    seed = read_process_seed(_seed_folder(tmp_path), replace_seeded=True)
    api = cast("DmwApiClient", _ReadOnlyApi({}, {}, projects=[]))

    with pytest.raises(SeedingFailedError, match="No project named 'Missing'"):
        seed_processes(api, seed, project_name="Missing", user=None)  # type: ignore[arg-type]


def test_replace_seeded_refuses_incompatible_modes(tmp_path: Path) -> None:
    seed = _seed_folder(tmp_path)
    (seed / "prepared").mkdir()
    with pytest.raises(SeedingFailedError, match="does not load prepared/"):
        read_process_seed(seed, with_prepared=True, replace_seeded=True)

    targeted = tmp_path / "targeted"
    targeted.mkdir()
    (targeted / "seed.json").write_text(
        compact_json_text(
            {
                "format": "dmw-seed/2",
                "items": ["../fictional-seed/items"],
                "replaces": {MODULE_ID: "a" * 40},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SeedingFailedError, match="omit --replace-seeded"):
        read_process_seed(targeted, replace_seeded=True)

    assert (
        command_main(
            [
                "--project",
                "Fictional",
                "--email",
                "ada@example.invalid",
                "--seed-directory",
                str(seed),
                "--replace-seeded",
                "--move-corpus-source",
            ]
        )
        == 1
    )


def test_canonical_match_returns_none_for_same_rdf_with_different_formatting(
    tmp_path: Path,
) -> None:
    seed = read_process_seed(_seed_folder(tmp_path, term="NewTerm"), replace_seeded=True)
    (mod_item,) = (item for item in seed.items if str(item.file.item_id) == MODULE_ID)
    stored = _canonical(_module(MODULE_ID, "NewTerm"))
    api = cast("DmwApiClient", _ReadOnlyApi({MODULE_ID: stored}, {MODULE_ID: LOADER_CS}))

    assert (
        replacement_for(
            api, ExistingItemPolicy.REPLACE_SEEDED, f"{MODULE_ID}@{git_blob_id(stored)}", mod_item
        )
        is None
    )


@pytest.mark.parametrize(
    ("pins_made_by", "raced"),
    [
        (LOADER_CS, False),
        # a followed import merged as the installation: no seed load made the pins (#321)
        (CURATOR_CS, False),
        # a person's merge between the loader's two reads: their file is no import base
        (CURATOR_CS, True),
    ],
)
def test_pin_drafts_refreshes_a_stale_hash_whenever_the_loader_made_the_draft(
    pins_made_by: str, *, raced: bool
) -> None:
    artifacts = SEED_ONTOLOGY / "items" / "artifacts"
    raw_pins = read_item_file(
        (artifacts / "dmw-process-ontology-upstream-modules.json").read_bytes()
    ).content
    assert isinstance(raw_pins, ArtifactContent)
    pins_model = UpstreamModules.model_validate(raw_pins.content)
    stale_pins = pins_model.model_copy(
        update={
            "modules": tuple(
                pin.model_copy(update={"item_sha256": "0" * 64}) for pin in pins_model.modules
            )
        }
    )
    stale_artifact = readable_json_bytes(
        {
            **raw_pins.model_dump(mode="json", by_alias=True),
            "item_id": ONTOLOGY_PINS,
            "format": "dmw-artifact/1",
            "content": stale_pins.model_dump(mode="json", exclude_none=True),
        }
    )
    process_bytes = b"# fictional updated process draft\n"
    terms_bytes = b"# fictional curator-edited terms draft\n"
    files = {
        ONTOLOGY_PINS: stale_artifact,
        ONTOLOGY_BINDINGS: (artifacts / "dmw-process-ontology-bindings.json").read_bytes(),
        PROCESS_DRAFT: process_bytes,
        TERMS_DRAFT: terms_bytes,
    }
    proposed_edits: list[object] = []

    class _PinApi(_ReadOnlyApi):
        def propose_change_set(
            self, _project_id: str, _title: str, edits: list[object], **_: object
        ) -> object:
            proposed_edits.extend(edits)

            class _Head:
                class _CS:
                    change_set_id = "pin-cs"

                change_set = _CS()

            return _Head()

        def review(self, _change_set_id: str) -> object:
            class _R:
                class _OF:
                    needs_acknowledgement = False

                class _S:
                    caller_can_merge = True

                class _Rev:
                    head = "h" * 40

                open_findings = _OF()
                summary = _S()
                review = _Rev()

            return _R()

        def merge(self, change_set_id: str, reviewed_head: str, reason: str, **_: object) -> None:
            pass

        @override
        def item_origins(
            self, project_id: str, item_id: str, version: str
        ) -> list[ItemVersionOrigin]:
            origins = super().item_origins(project_id, item_id, version)
            if not raced or item_id != PROCESS_DRAFT:
                return origins
            loaders = f"{item_id}@{git_blob_id(b'# the loader version\n')}"
            return [origins[0].model_copy(update={"reference": loaders})]

    api = cast(
        "DmwApiClient",
        _PinApi(
            files,
            {ONTOLOGY_PINS: pins_made_by, PROCESS_DRAFT: LOADER_CS, TERMS_DRAFT: CURATOR_CS},
        ),
    )
    report = pin_drafts(api, PROJECT, read_process_seed(SEED_ONTOLOGY))

    assert report is not None
    if raced:
        assert (report.recorded, proposed_edits) == ((), []), "the person's file keeps no hash"
        return
    assert report.recorded == (PROCESS_DRAFT,)
    assert report.edited == ()
    assert len(proposed_edits) == 1
    written = UpstreamModules.model_validate(proposed_edits[0]["content"]["content"])  # type: ignore[index]
    assert written.pin_of(PROCESS_DRAFT).item_sha256 == hashlib.sha256(process_bytes).hexdigest()  # type: ignore[union-attr]
    assert written.pin_of(TERMS_DRAFT).item_sha256 == "0" * 64  # type: ignore[union-attr]
    # The next import of a newer file finds no edit made in the project to keep (`local_edits`)
    recorded = written.pin_of(PROCESS_DRAFT)
    assert recorded is not None
    newer = recorded.model_copy(update={"commit": "d" * 40})
    plan = PlannedImport(
        pins=UpstreamModules(modules=(newer,)), changed=(ModuleSource(pin=newer, text="new\n"),)
    )
    stored = {PROCESS_DRAFT: hashlib.sha256(process_bytes).hexdigest()}
    assert lost_local_edits(written, plan, stored, given=lambda _: "e" * 64) == ()


def test_replace_seeded_adds_held_pins_while_keeping_draft_hashes() -> None:
    seed = read_process_seed(SEED_ONTOLOGY, replace_seeded=True)
    (pins_item,) = (item for item in seed.items if str(item.file.item_id) == ONTOLOGY_PINS)
    assert isinstance(pins_item.file.content, ArtifactContent)
    full_pins = UpstreamModules.model_validate(pins_item.file.content.content)
    # Earlier release pins held only the two drafts (with recorded hashes), no held imports yet.
    older_modules = tuple(
        pin.model_copy(
            update={"item_sha256": "1" * 64 if pin.module == PROCESS_DRAFT else "2" * 64}
        )
        for pin in full_pins.modules
        if pin.module in {PROCESS_DRAFT, TERMS_DRAFT}
    )
    older_pins = readable_json_bytes(
        {
            **pins_item.file.content.model_dump(mode="json", by_alias=True),
            "item_id": ONTOLOGY_PINS,
            "format": "dmw-artifact/1",
            "content": full_pins.model_copy(update={"modules": older_modules}).model_dump(
                mode="json", exclude_none=True
            ),
        }
    )
    api = cast(
        "DmwApiClient", _ReadOnlyApi({ONTOLOGY_PINS: older_pins}, {ONTOLOGY_PINS: LOADER_CS})
    )
    plan = replacement_for(
        api,
        ExistingItemPolicy.REPLACE_SEEDED,
        f"{ONTOLOGY_PINS}@{git_blob_id(older_pins)}",
        pins_item,
    )

    assert plan is not None
    assert plan.content is not None
    planned = UpstreamModules.model_validate(plan.content.content)
    assert len(planned.modules) == 4
    assert planned.pin_of(PROCESS_DRAFT).item_sha256 == "1" * 64  # type: ignore[union-attr]
    assert planned.pin_of(TERMS_DRAFT).item_sha256 == "2" * 64  # type: ignore[union-attr]
    held = [pin for pin in planned.modules if pin.module not in {PROCESS_DRAFT, TERMS_DRAFT}]
    assert all(pin.item_sha256 is not None for pin in held)


def test_pins_binding_skips_when_layer_already_plans_bindings() -> None:
    artifacts = SEED_ONTOLOGY / "items" / "artifacts"
    raw = read_item_file((artifacts / "dmw-process-ontology-bindings.json").read_bytes()).content
    assert isinstance(raw, ArtifactContent)
    unbound = readable_json_bytes(
        {
            **raw.model_dump(mode="json", by_alias=True),
            "item_id": ONTOLOGY_BINDINGS,
            "format": "dmw-artifact/1",
            "content": {**raw.content, "roles": {}},  # type: ignore[dict-item]
        }
    )
    api = cast("DmwApiClient", _ReadOnlyApi({ONTOLOGY_BINDINGS: unbound}, {}))
    seed = read_process_seed(SEED_ONTOLOGY, replace_seeded=True)

    assert pins_binding(api, PROJECT, seed, planned_item_ids=frozenset({ONTOLOGY_BINDINGS})) == ()
    assert len(pins_binding(api, PROJECT, seed)) == 1
