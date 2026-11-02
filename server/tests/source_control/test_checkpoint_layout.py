"""The layout of a project checkpoint, `dmw-checkpoint/1` (ADR-0042, built provisionally,
awaiting acceptance): the project's own Git as one repository (requirements §11, F6; J-02 (a)
and Johannes's choice of 2 Nov, "Download only"). Pure: no repository is touched. Fictional
data only."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from dmw.content.domain.collections import CollectionKind, CollectionRecord
from dmw.content.git_host.checkpoints.layout import (
    CHECKPOINT_FORMAT,
    MANIFEST_REFERENCE,
    ProjectCheckpoint,
    checkpoint_file_name,
    checkpoint_reference,
    manifest_document,
    repository_checkpoint,
)
from dmw.content.versioning.ports import ReferenceName
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId

PROJECT = ProjectId.parse("01a15e50-0000-7000-8000-00000000c0de")
CONTENT = CollectionId.parse("01a15e50-0000-7000-8000-000000000c01")
SOURCE_A = CollectionId.parse("01a15e50-0000-7000-8000-000000000a01")
SOURCE_B = CollectionId.parse("01a15e50-0000-7000-8000-000000000b01")
WORKSPACE = CollectionId.parse("01a15e50-0000-7000-8000-000000000d01")
TAKEN_AT = datetime(2026, 11, 2, 9, 30, tzinfo=UTC)
FIRST = GitObjectId.parse("1" * 40)
SECOND = GitObjectId.parse("2" * 40)
THIRD = GitObjectId.parse("3" * 40)


def _ref(text: str) -> ReferenceName:
    return ReferenceName(text)


def _record(collection_id: CollectionId, kind: CollectionKind, name: str) -> CollectionRecord:
    return CollectionRecord(
        collection_id=collection_id,
        project_id=PROJECT,
        kind=kind,
        name=name,
        created_by=UserId.parse("01a15e50-0000-7000-8000-0000000000a5"),
        created_at=TAKEN_AT,
    )


def test_a_branch_keeps_its_name_under_its_repositorys_kind_and_id() -> None:
    # Spec: ADR-0042 D2; the IDs keep two repositories' `main` apart (SC-22).
    assert checkpoint_reference(CollectionKind.SOURCE, SOURCE_A, _ref("refs/heads/main")) == _ref(
        f"refs/heads/source/{SOURCE_A}/main"
    )
    assert checkpoint_reference(
        CollectionKind.WORKSPACE, WORKSPACE, _ref("refs/heads/users/u1/work")
    ) == _ref(f"refs/heads/workspace/{WORKSPACE}/users/u1/work")


def test_every_other_kept_ref_is_a_tag_under_the_same_prefix() -> None:
    # Spec: ADR-0042 D2: DMW's never-moved refs (archived change sets, a project's start)
    # and any tag stay in the checkpoint as tags; the original name follows the prefix.
    content = CollectionKind.PROJECT_CONTENT
    assert checkpoint_reference(content, CONTENT, _ref("refs/dmw/change-sets/c1/merged")) == _ref(
        f"refs/tags/project_content/{CONTENT}/dmw/change-sets/c1/merged"
    )
    assert checkpoint_reference(content, CONTENT, _ref("refs/dmw/start")) == _ref(
        f"refs/tags/project_content/{CONTENT}/dmw/start"
    )
    assert checkpoint_reference(CollectionKind.SOURCE, SOURCE_A, _ref("refs/tags/v1")) == _ref(
        f"refs/tags/source/{SOURCE_A}/tags/v1"
    )


def test_a_mirrors_tracking_refs_and_a_pushs_intake_are_left_out() -> None:
    # Spec: ADR-0042 D2: tracking refs hold an upstream's state, not DMW's; the intake
    # namespace holds a push still being checked.
    assert (
        checkpoint_reference(CollectionKind.SOURCE, SOURCE_A, _ref("refs/dmw/mirror/main")) is None
    )
    assert (
        checkpoint_reference(
            CollectionKind.SOURCE, SOURCE_A, _ref("refs/namespaces/q/refs/heads/main")
        )
        is None
    )


def test_a_repository_checkpoint_maps_what_it_keeps_and_says_how_to_restore_it() -> None:
    # Spec: ADR-0042 D2, D4: restoring by hand fetches a repository's refs back to their
    # original names with two refspecs, the inverse of the mapping.
    record = _record(SOURCE_A, CollectionKind.SOURCE, "Fictional register")
    taken = repository_checkpoint(
        record,
        {
            _ref("refs/heads/main"): FIRST,
            _ref("refs/dmw/mirror/main"): SECOND,
            _ref("refs/heads/topic"): THIRD,
        },
    )

    assert [(str(r.original), str(r.checkpoint), r.target) for r in taken.references] == [
        ("refs/heads/main", f"refs/heads/source/{SOURCE_A}/main", FIRST),
        ("refs/heads/topic", f"refs/heads/source/{SOURCE_A}/topic", THIRD),
    ]
    assert taken.restore_refspecs == (
        f"refs/heads/source/{SOURCE_A}/*:refs/heads/*",
        f"refs/tags/source/{SOURCE_A}/*:refs/*",
    )


def test_the_manifest_names_every_repository_and_each_ref_with_its_object() -> None:
    # Spec: ADR-0042 D3 and SC-22: a manifest maps original repositories, refs and object IDs
    # to the checkpoint; two sources with a `main` stay apart.
    checkpoint = ProjectCheckpoint(
        project_id=PROJECT,
        project_name="Fictional letters",
        taken_at=TAKEN_AT,
        main_branch_name="main",
        repositories=(
            repository_checkpoint(
                _record(SOURCE_A, CollectionKind.SOURCE, "Register A"),
                {_ref("refs/heads/main"): FIRST},
            ),
            repository_checkpoint(
                _record(SOURCE_B, CollectionKind.SOURCE, "Register B"),
                {_ref("refs/heads/main"): SECOND},
            ),
        ),
    )

    document = json.loads(manifest_document(checkpoint))

    assert document["format"] == CHECKPOINT_FORMAT == "dmw-checkpoint/1"
    assert document["project"] == {"id": str(PROJECT), "name": "Fictional letters"}
    assert document["taken_at"] == "2026-11-02T09:30:00+00:00"
    assert document["main_branch"] == "main"
    by_name = {repository["name"]: repository for repository in document["repositories"]}
    assert by_name["Register A"]["id"] == str(SOURCE_A)
    assert by_name["Register A"]["kind"] == "source"
    assert by_name["Register A"]["archived"] is False
    assert by_name["Register A"]["references"] == [
        {
            "original": "refs/heads/main",
            "checkpoint": f"refs/heads/source/{SOURCE_A}/main",
            "object": str(FIRST),
        }
    ]
    assert by_name["Register B"]["references"][0]["object"] == str(SECOND)
    assert {str(r.checkpoint) for r in checkpoint.references} == {
        f"refs/heads/source/{SOURCE_A}/main",
        f"refs/heads/source/{SOURCE_B}/main",
    }
    assert str(MANIFEST_REFERENCE) == "refs/heads/dmw-checkpoint"


def test_the_file_is_named_after_the_project_and_the_day() -> None:
    # Spec: ADR-0042 D4; a plain ASCII name every system can save.
    en_dash, o_umlaut = chr(0x2013), chr(0xF6)
    assert (
        checkpoint_file_name(f"Regesta B{o_umlaut}hmen (RG) {en_dash} 1890", TAKEN_AT)
        == "regesta-bohmen-rg-1890-checkpoint-2026-11-02.bundle"
    )
    assert checkpoint_file_name(f"{en_dash}?!", TAKEN_AT) == "project-checkpoint-2026-11-02.bundle"
