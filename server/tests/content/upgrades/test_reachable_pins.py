"""Whether an item version reaches release 2's terms through what it pins (AR-01), and that
an answer resting on a version the given stores lack is never cached: a later read with the
whole closure's stores must see it. Fictional items only; no database."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.upgrades.process_ontology_1.currentness import reaches_old_terms
from dmw.kernel.refs import GitObjectId
from tests.content.upgrades.release_2 import STEP_FILE, STEP_ID, file_bytes, workflow_file
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.versioning.ports import VersionStore

OLD_STEP: Final = GitObjectId("1" * 40)
WORKFLOW: Final = GitObjectId("2" * 40)
CURRENT_STEP: Final = GitObjectId("3" * 40)
ARTIFACT: Final = GitObjectId("4" * 40)
ARTIFACT_ID: Final = "019a1111-0000-7000-8000-0000000000c1"
TYPES: Final = core_types()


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
    assert reaches_old_terms(WORKFLOW, (library,), codec, known, TYPES) is False
    assert WORKFLOW not in known

    # With the library it depends on, the old step is found through the pin.
    assert reaches_old_terms(WORKFLOW, (library, dependency), codec, known, TYPES) is True
    assert known == {WORKFLOW: True, OLD_STEP: True}


@pytest.mark.parametrize("named_in", [WORKFLOW, ARTIFACT], ids=["description", "artifact"])
def test_a_version_named_in_prose_or_an_artifact_is_no_dependency(named_in: GitObjectId) -> None:
    """PG-5: only structured fields pin; a run reads neither a description nor a value an
    artifact records, so naming an old version there holds nothing."""
    old_step = f"{STEP_ID}@{OLD_STEP}"
    described = {**workflow_file(f"{STEP_ID}@{CURRENT_STEP}"), "description": old_step}
    cited: dict[str, JsonValue] = {
        "content": {"citation": old_step},
        "derived_from": [],
        "description": "A fictional note that cites a step version.",
        "format": "dmw-artifact/1",
        "item_id": ARTIFACT_ID,
        "media_type": "application/json",
        "name": "Fictional citation",
        "schema": "fictional-citation/1",
    }
    store = _store(
        {
            OLD_STEP: file_bytes(STEP_FILE),
            CURRENT_STEP: file_bytes({**STEP_FILE, "instructions": "Name the parameter."}),
            WORKFLOW: file_bytes(described),
            ARTIFACT: file_bytes(cited),
        }
    )

    assert reaches_old_terms(named_in, (store,), item_file_codec(), {}, TYPES) is False
