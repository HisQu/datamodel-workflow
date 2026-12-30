"""Spec (ontology-self-pin; draft_pins.py): a load records a draft as its pin's import base
only when the loader made the draft's latest version. A draft a person changed in DMW since
the seed loaded it keeps no hash and is reported, so the first import names the change
(`local_edits`) and never drops it. A stale hash is refreshed whenever the loader made the
draft's version it read, whoever made the pins (#321). Pure: API stand-ins with fictional
versions."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast, override

import pytest

from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import read_item_file
from dmw.content.public.reviews import UpstreamModules
from dmw.content.term_alignment.upstream_imports import (
    ModuleSource,
    PlannedImport,
    lost_local_edits,
)
from dmw.kernel.ids import CollectionId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import read_process_seed
from dmw.seeding.api_client import ItemMadeBy, ItemVersionOrigin, ProjectContentSummary
from dmw.seeding.change_set_answers import ChangeSetSummary
from dmw.seeding.draft_pins import pin_drafts
from dmw.seeding.process_seed import git_blob_id
from tests.seeding.test_replace_seeded import (
    CURATOR_CS,
    LOADER_CS,
    ONTOLOGY_BINDINGS,
    ONTOLOGY_PINS,
    PROJECT,
    SEED_ONTOLOGY,
    _ReadOnlyApi,
)

if TYPE_CHECKING:
    from dmw.seeding.api_client import DmwApiClient

SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
PINS: Final = "01a25845-275d-7201-a033-e0003365f2f8"
BINDINGS: Final = "01a18133-0fa7-74d5-8adb-33191a40d0a9"
PROCESS_DRAFT: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
TERMS_DRAFT: Final = "01a1812f-c444-7725-a8a7-438d52a62dd8"
LOADER: Final = "loader-change-set"
PERSON: Final = "a-curators-change-set"
COMMIT: Final = "c" * 40


class _Project:
    """The project after an earlier load and a person's edits: each draft's versions, newest
    first, by the change set that made them; the seed's own pins and bindings files."""

    def __init__(self, made_by: dict[str, list[str]]) -> None:
        self._made_by = made_by
        artifacts = SEED / "items" / "artifacts"
        self._files = {
            PINS: (artifacts / "dmw-process-ontology-upstream-modules.json").read_bytes(),
            BINDINGS: (artifacts / "dmw-process-ontology-bindings.json").read_bytes(),
            PROCESS_DRAFT: b"# a fictional stored draft\n",
            TERMS_DRAFT: b"# another fictional stored draft\n",
        }

    def change_sets(self, project_id: str, *, state: str) -> list[ChangeSetSummary]:
        del project_id
        if state == "open":
            return []
        return [
            ChangeSetSummary(
                change_set_id=LOADER, title="Seed dmw-process-ontology: items", state=state
            ),
            ChangeSetSummary(change_set_id=PERSON, title="A fictional curator's edit", state=state),
        ]

    def item_reference(self, project_id: str, item_id: str) -> str | None:
        del project_id
        return f"{item_id}@{'b' * 40}" if item_id in self._files else None

    def item_file(self, reference: str) -> bytes:
        return self._files[reference.split("@", maxsplit=1)[0]]

    def project_content(self, project_id: str) -> ProjectContentSummary:
        del project_id
        return ProjectContentSummary(latest_version=f"{CollectionId.generate()}@{COMMIT}")

    def item_origins(self, project_id: str, item_id: str, version: str) -> list[ItemVersionOrigin]:
        del project_id
        assert version == COMMIT
        return [
            ItemVersionOrigin(
                reference=f"{item_id}@{'b' * 40}",
                introduced_in=f"collection@{COMMIT}",
                made_by=ItemMadeBy(
                    change_set_id=change_set, thread=None, workflow=None, origin_entries=[]
                ),
            )
            for change_set in self._made_by[item_id]
        ]


def test_a_draft_a_person_changed_since_the_load_keeps_no_hash_and_is_reported() -> None:
    project = _Project({PROCESS_DRAFT: [PERSON, LOADER], TERMS_DRAFT: [PERSON, LOADER]})

    pins = pin_drafts(cast("DmwApiClient", project), "project-1", read_process_seed(SEED))

    assert pins is not None
    assert (pins.recorded, set(pins.edited), pins.bound) == (
        (),
        {PROCESS_DRAFT, TERMS_DRAFT},
        False,
    )
    assert pins.change_set_id is None, "nothing is written for a draft a person changed"


@pytest.mark.parametrize(
    ("pins_made_by", "raced"),
    [
        (LOADER_CS, False),
        # a followed import merged as the installation: no seed load made the pins (#321)
        (CURATOR_CS, False),
        # the latest version the check finds is not the one hashed: no hash is recorded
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
