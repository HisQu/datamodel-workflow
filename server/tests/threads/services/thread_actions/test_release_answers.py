"""Spec: ADR-0026-D2 with ADR-0033 D3, a merge asked for in a Thread's review step records
the release the curator confirmed, per-item bumps included; an answer without them is
stored as before. Fictional data only."""

from __future__ import annotations

from dmw.content.public.reviews import ReleaseNote, VersionBump
from dmw.kernel.ids import ItemId
from dmw.threads import ReleaseAnswer


def test_a_release_answer_carries_the_confirmed_item_bumps_to_module_b() -> None:
    release = ReleaseNote(
        note="Fictional change line",
        version_bump=VersionBump.MINOR,
        item_bumps={ItemId.generate(): VersionBump.PATCH},
    )

    answer = ReleaseAnswer.of(release)

    assert answer.release_note() == release
    stored = ReleaseAnswer.of(ReleaseNote(note="Fictional", version_bump=None))
    assert stored.model_dump(mode="json") == {"note": "Fictional", "version_bump": None}
