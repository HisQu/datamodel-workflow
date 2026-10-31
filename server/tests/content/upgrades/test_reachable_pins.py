"""Whether an item version reaches release 2's terms through what it pins (AR-01), and that
an answer resting on a version the given stores lack is never cached: a later read with the
whole closure's stores must see it. What a declared default pins follows the data types it is
read with, so an answer is kept for those types only. Fictional items only; no database."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import TypeModel, core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.upgrades.process_ontology_1.currentness import (
    KnownAnswers,
    is_current,
    reaches_old_terms,
)
from dmw.content.versioning.ports import RepositoryPath, StoredFile
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId
from tests.content.fictional_definitions import note_step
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
CHOICE: Final = "https://example.invalid/fictional-types#Choice"
NOTE: Final = GitObjectId("5" * 40)
NOTE_ID: Final = "019a1111-0000-7000-8000-0000000000c2"
COMMIT: Final = GitObjectId("6" * 40)


class _Blobs:
    """A store that holds only some blobs, as one library's repository does."""

    def __init__(self, blobs: dict[GitObjectId, bytes]) -> None:
        self._blobs = blobs

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        return self._blobs.get(blob)


def _store(blobs: dict[GitObjectId, bytes]) -> VersionStore:
    return cast("VersionStore", _Blobs(blobs))


class _OneStep(_Blobs):
    """A commit whose tree holds the step `NOTE` and nothing else."""

    def list_files(self, commit: GitObjectId, directory: RepositoryPath) -> list[StoredFile]:
        assert commit == COMMIT
        if directory != RepositoryPath("steps"):
            return []
        (path,) = item_paths(ProjectItemKind.STEP, ItemId.parse(NOTE_ID))
        return [StoredFile(path, NOTE)]


def _choosing(default: str) -> bytes:
    """A step file whose optional input takes an item version or a `Choice`, declared with
    `default`."""
    step = note_step("Note a choice", "item", default)
    (declared,) = step.definition.declared_inputs or ()
    either = declared.model_copy(update={"accepts": (*declared.accepts, TypeRef(type=CHOICE))})
    definition = step.definition.model_copy(update={"declared_inputs": (either,)})
    return item_file_codec().serialise(
        ItemId.parse(NOTE_ID), step.model_copy(update={"definition": definition})
    )


def _choice_as(base: BaseType) -> TypeModel:
    """The shipped types with `Choice` a kind of `base`."""
    return TypeModel(parents={**TYPES.parents, CHOICE: (base.value,)})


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


def test_what_a_default_pins_follows_the_types_each_version_reads_it_with() -> None:
    """Spec: C1-01 (Sol r1 S2); ADR-0032 D7: a default names a version only where its input
    does not take it as given. One unchanged step, read at a version whose model makes
    `Choice` text and then at one that makes it a number, pins nothing at the first and the
    old step at the second, so only the second reaches release 2's terms; an answer kept
    for the first is not the second's."""
    store = cast(
        "VersionStore",
        _OneStep({NOTE: _choosing(f"{STEP_ID}@{OLD_STEP}"), OLD_STEP: file_bytes(STEP_FILE)}),
    )
    codec = item_file_codec()
    known = KnownAnswers()

    assert is_current(store, COMMIT, codec, known, types=_choice_as(BaseType.STRING)) is True
    assert is_current(store, COMMIT, codec, known, types=_choice_as(BaseType.INTEGER)) is False
