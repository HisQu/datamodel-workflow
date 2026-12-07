"""Spec (F158 part 3, its owner's decisions of 3 Nov): what people built on a Run from outside
it keeps the Run from its erasure, named by kind and ID, and the Run stays. Module C answers it
once for every removal of Runs (`RunRemoval.built_on`, finding M2-3 of the consolidation audit,
2 Dec). Fictional data only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.api.threads_setup import _ok
from tests.e2e.test_run_erasure import BACKUP, _erasure, _result_runs, _root, _runs_of
from tests.support import at, each

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def test_a_memory_quoting_the_run_keeps_it(extracted_world: ApiWorld) -> None:
    """The attack list's memory case: a memory someone kept from the Run's entries is theirs,
    so the Run is named as kept and the erasure refuses, erasing nothing."""
    root = _root(extracted_world)
    said = extracted_world.client.post(
        f"/api/threads/{root}/messages",
        json={"text": "Ortwin's vita names Bremen.", "client_message_id": "worth-keeping"},
        headers=extracted_world.headers,
    )
    assert said.status_code in {200, 201}, said.text
    entry = f"{root}#{at(said.json(), 'number')}"
    kept = extracted_world.client.post(
        f"/api/projects/{extracted_world.project_id}/memories",
        json={"title": "Bremen", "sources": [{"entry": entry, "quote": "Bremen"}]},
        headers=extracted_world.headers,
    )
    assert kept.status_code == 201, kept.text

    status, dry = _erasure(extracted_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    assert each(at(dry, "inventory", "kept", "memories")), at(dry, "inventory", "kept")
    status, refused = _erasure(
        extracted_world,
        {
            "thread_ids": [root],
            "dry_run": False,
            "confirmed": str(at(dry, "digest")),
            "backup": BACKUP,
        },
    )
    assert (status, at(refused, "code")) == (409, "illegal_state_transition"), refused
    assert _ok(extracted_world.client.get(f"/api/threads/{root}", headers=extracted_world.headers))
    assert _runs_of(dry, root) & _result_runs(extracted_world), "nothing was erased"


def test_a_comment_on_the_runs_entry_keeps_it(extracted_world: ApiWorld) -> None:
    """A comment on one of the Run's entries is someone else's: what keeps a Run from every
    removal (`RunRemoval.built_on`), so its erasure names it by ID and the Run stays."""
    root = _root(extracted_world)
    commented = extracted_world.client.post(
        f"/api/projects/{extracted_world.project_id}/comments",
        json={"subject_kind": "thread_entry", "subject": f"{root}#1", "body": "A fictional note."},
        headers=extracted_world.headers,
    )
    assert commented.status_code == 201, commented.text

    status, dry = _erasure(extracted_world, {"thread_ids": [root], "dry_run": True})

    assert status == 200, dry
    assert at(dry, "erasable") is False
    assert at(dry, "inventory", "kept", "comments") == [at(commented.json(), "comment_id")]
    assert _ok(extracted_world.client.get(f"/api/threads/{root}", headers=extracted_world.headers))
