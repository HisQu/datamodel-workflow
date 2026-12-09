"""Spec (ontology-self-pin; draft_pins.py): a load records a draft as its pin's import base
only when the loader made the draft's latest version. A draft a person changed in DMW since
the seed loaded it keeps no hash and is reported, so the first import names the change
(`local_edits`) and never drops it. Pure: an API stand-in with fictional versions."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

from dmw.kernel.ids import CollectionId
from dmw.seeding import read_process_seed
from dmw.seeding.api_client import (
    ChangeSetSummary,
    ItemMadeBy,
    ItemVersionOrigin,
    ProjectContentSummary,
)
from dmw.seeding.draft_pins import pin_drafts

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
