"""Pure preflight of an open draft (`preflight_project` with `only` and `moved`): when a
draft's touched definitions need a rewrite commit, its untouched bindings artifact carries the
library pin move in the same commit while keeping everything else in the draft's bindings as
the draft has it; a draft whose touched items need no rewrite leaves bindings untouched.
Fictional items only; no database."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, cast

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.prompts import PromptContent
from dmw.content.project.item_kinds import ProjectItemKind, item_path, item_paths
from dmw.content.upgrades.process_ontology_1.preflight import (
    PinnedLibrary,
    UpgradeState,
    preflight_project,
)
from dmw.content.versioning.ports import RepositoryPath, StoredFile
from dmw.kernel.ids import CollectionId, ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.content.upgrades.release_2 import STEP_FILE, STEP_ID, file_bytes, workflow_file
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from dmw.content.versioning.ports import VersionStore

COMMIT = GitObjectId("6" * 40)


class _Blobs:
    def __init__(self, blobs: dict[GitObjectId, bytes]) -> None:
        self._blobs = blobs

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        return self._blobs.get(blob)


class _Tree(_Blobs):
    def __init__(self, blobs: dict[GitObjectId, bytes], files: list[StoredFile]) -> None:
        super().__init__(blobs)
        self._files = files

    def list_files(self, commit: GitObjectId, directory: RepositoryPath) -> list[StoredFile]:
        assert commit == COMMIT
        return [entry for entry in self._files if entry.path.segments[0] == directory.text]

    def blob_id_of(self, content: bytes) -> GitObjectId:
        header = f"blob {len(content)}\0".encode()
        return GitObjectId(hashlib.sha1(header + content, usedforsecurity=False).hexdigest())


def test_draft_preflight_moves_untouched_bindings_library_pin_and_keeps_other_fields() -> None:
    """Spec: Contract A: planning a draft with `only` (touched items) moves the stale library
    pin in untouched bindings in the same edit list when touched definitions change, keeping
    everything else in the draft's bindings as it is, and touches nothing when no touched item
    changes."""
    codec = item_file_codec()
    types = core_types()
    lib_project, lib_collection = ProjectId.generate(), CollectionId.generate()
    old_lib = CollectionVersionRef(lib_collection, GitObjectId("1" * 40))
    new_lib = CollectionVersionRef(lib_collection, GitObjectId("2" * 40))
    old_step_blob, new_step_blob = GitObjectId("3" * 40), GitObjectId("4" * 40)
    lib_step_path = item_paths(ProjectItemKind.STEP, ItemId.parse(STEP_ID))[0]

    class _LibraryStore(_Blobs):
        def list_files(self, commit: GitObjectId, directory: RepositoryPath) -> list[StoredFile]:
            if directory != RepositoryPath("steps"):
                return []
            blob = old_step_blob if commit == old_lib.commit else new_step_blob
            return [StoredFile(lib_step_path, blob)]

    lib_store = cast(
        "VersionStore",
        _LibraryStore(
            {
                old_step_blob: file_bytes(STEP_FILE),
                new_step_blob: file_bytes({**STEP_FILE, "instructions": "Name the parameter."}),
            }
        ),
    )
    bindings_id = ItemId.parse("019a1111-0000-7000-8000-0000000000f1")
    role_target_id = "019a1111-0000-7000-8000-0000000000f2"
    wf_id = ItemId.parse("019a1111-0000-7000-8000-0000000000f3")
    prompt_id = ItemId.parse("019a1111-0000-7000-8000-0000000000f4")

    def _blob(content: bytes) -> GitObjectId:
        header = f"blob {len(content)}\0".encode()
        return GitObjectId(hashlib.sha1(header + content, usedforsecurity=False).hexdigest())

    bindings_bytes = file_bytes(
        {
            "content": {
                "libraries": {str(lib_project): str(old_lib)},
                "module": "project",
                "roles": {"notes": role_target_id},
            },
            "derived_from": [],
            "description": "Draft bindings description kept as written.",
            "format": "dmw-artifact/1",
            "item_id": str(bindings_id),
            "media_type": "application/json",
            "name": "Project bindings",
            "schema": "dmw-bindings/1",
        }
    )
    wf_bytes = file_bytes({**workflow_file(f"{STEP_ID}@{old_step_blob}"), "item_id": str(wf_id)})
    prompt_bytes = codec.serialise(
        prompt_id, PromptContent(kind="prompt", name="Fictional prompt", text="Hi.\n")
    )
    bindings_blob, wf_blob, prompt_blob = (
        _blob(bindings_bytes),
        _blob(wf_bytes),
        _blob(prompt_bytes),
    )
    project_store = cast(
        "VersionStore",
        _Tree(
            {bindings_blob: bindings_bytes, wf_blob: wf_bytes, prompt_blob: prompt_bytes},
            [
                StoredFile(
                    item_path(ProjectItemKind.ARTIFACT, bindings_id, ".json"), bindings_blob
                ),
                StoredFile(item_paths(ProjectItemKind.WORKFLOW, wf_id)[0], wf_blob),
                StoredFile(item_paths(ProjectItemKind.PROMPT, prompt_id)[0], prompt_blob),
            ],
        ),
    )
    pinned = PinnedLibrary(
        project_id=lib_project,
        pinned=old_lib,
        latest=new_lib,
        store=lib_store,
        pinned_is_current=False,
        latest_is_current=True,
    )
    moves = {
        str(old_lib): str(new_lib),
        f"{STEP_ID}@{old_step_blob}": f"{STEP_ID}@{new_step_blob}",
    }
    collection = CollectionVersionRef(CollectionId.generate(), COMMIT)

    # 1. Draft touching the Workflow only: edits carry both the Workflow repin and the bindings
    #    library pin move, preserving roles and description.
    moved = preflight_project(
        project_store,
        collection,
        codec,
        libraries=(pinned,),
        closure_stores=(lib_store,),
        closure_modules=lambda: (),
        types=types,
        only=frozenset({wf_id}),
        moved=moves,
    )
    assert moved.state is UpgradeState.UPGRADABLE
    by_item = {edit.item_id: edit for edit in moved.edits}
    assert set(by_item) == {wf_id, bindings_id}
    moved_bindings = by_item[bindings_id].content.model_dump(mode="json")
    assert moved_bindings["description"] == "Draft bindings description kept as written."
    assert moved_bindings["content"] == {
        "libraries": {str(lib_project): str(new_lib)},
        "module": "project",
        "roles": {"notes": role_target_id},
        "workflows": [],
        "starters": {},
        "maintained": {},
    }

    # 2. Draft touching only an already-current prompt: no rewrites needed, bindings untouched.
    untouched = preflight_project(
        project_store,
        collection,
        codec,
        libraries=(pinned,),
        closure_stores=(lib_store,),
        closure_modules=lambda: (),
        types=types,
        only=frozenset({prompt_id}),
        moved=moves,
    )
    assert untouched.state is UpgradeState.CURRENT
    assert untouched.edits == ()
