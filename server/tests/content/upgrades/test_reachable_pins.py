"""Whether an item version reaches release 2's terms through what it pins (AR-01), and that
an answer resting on a version the given stores lack is never cached: a later read with the
whole closure's stores must see it. Fictional items only; no database."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast

from dmw.content.upgrades.process_ontology_1.preflight import reaches_old_terms
from dmw.kernel.refs import GitObjectId
from tests.content.upgrades.release_2 import STEP_FILE, STEP_ID, file_bytes, workflow_file
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from dmw.content.versioning.ports import VersionStore

OLD_STEP: Final = GitObjectId("1" * 40)
WORKFLOW: Final = GitObjectId("2" * 40)


class _Blobs:
    """A store that holds only some blobs, as one library's repository does."""

    def __init__(self, blobs: dict[GitObjectId, bytes]) -> None:
        self._blobs = blobs

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        return self._blobs.get(blob)


def _store(blobs: dict[GitObjectId, bytes]) -> VersionStore:
    return cast("VersionStore", _Blobs(blobs))


def test_a_pin_into_a_store_not_given_is_not_cached_as_current() -> None:
    library = _store({WORKFLOW: file_bytes(workflow_file(f"{STEP_ID}@{OLD_STEP}"))})
    dependency = _store({OLD_STEP: file_bytes(STEP_FILE)})
    known: dict[GitObjectId, bool] = {}
    codec = item_file_codec()

    # The library alone cannot read the step its Workflow pins: current for now, unknown.
    assert reaches_old_terms(WORKFLOW, (library,), codec, known) is False
    assert WORKFLOW not in known

    # With the library it depends on, the old step is found through the pin.
    assert reaches_old_terms(WORKFLOW, (library, dependency), codec, known) is True
    assert known == {WORKFLOW: True, OLD_STEP: True}
