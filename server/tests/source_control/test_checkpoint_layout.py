"""The layout of a project checkpoint, `dmw-checkpoint/1` (ADR-0042, built provisionally,
awaiting acceptance): the project's own Git as one repository (requirements §11, F6; J-02 (a)
and Johannes's choice of 2 Nov, "Download only"). Pure: no repository is touched. Fictional
data only."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from dmw.content.domain.collections import CollectionKind, CollectionRecord
from dmw.content.git_host.checkpoints.layout import (
    checkpoint_reference,
)
from dmw.content.versioning.ports import ReferenceName
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId

PROJECT = ProjectId.parse("01a15e50-0000-7000-8000-00000000c0de")
CONTENT = CollectionId.parse("01a15e50-0000-7000-8000-000000000c01")
SOURCE_A = CollectionId.parse("01a15e50-0000-7000-8000-000000000a01")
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


@pytest.mark.parametrize(
    ("kind", "collection", "ref", "kept_as"),
    [
        # Spec: ADR-0042 D2; the IDs keep two repositories' `main` apart (SC-22).
        (CollectionKind.SOURCE, SOURCE_A, "refs/heads/main", f"refs/heads/source/{SOURCE_A}/main"),
        (
            CollectionKind.WORKSPACE,
            WORKSPACE,
            "refs/heads/users/u1/work",
            f"refs/heads/workspace/{WORKSPACE}/users/u1/work",
        ),
        # Spec: ADR-0042 D2: DMW's never-moved refs (archived change sets, a project's start)
        # and any tag stay in the checkpoint as tags; the original name follows the prefix.
        (
            CollectionKind.PROJECT_CONTENT,
            CONTENT,
            "refs/dmw/change-sets/c1/merged",
            f"refs/tags/project_content/{CONTENT}/dmw/change-sets/c1/merged",
        ),
        (
            CollectionKind.PROJECT_CONTENT,
            CONTENT,
            "refs/dmw/start",
            f"refs/tags/project_content/{CONTENT}/dmw/start",
        ),
        (CollectionKind.SOURCE, SOURCE_A, "refs/tags/v1", f"refs/tags/source/{SOURCE_A}/tags/v1"),
        # Spec: ADR-0042 D2: tracking refs hold an upstream's state, not DMW's; the intake
        # namespace holds a push still being checked.
        (CollectionKind.SOURCE, SOURCE_A, "refs/dmw/mirror/main", None),
        (CollectionKind.SOURCE, SOURCE_A, "refs/namespaces/q/refs/heads/main", None),
    ],
)
def test_a_branch_keeps_its_name_under_its_repositorys_kind_and_id(
    kind: CollectionKind, collection: CollectionId, ref: str, kept_as: str | None
) -> None:
    expected = None if kept_as is None else _ref(kept_as)
    assert checkpoint_reference(kind, collection, _ref(ref)) == expected
