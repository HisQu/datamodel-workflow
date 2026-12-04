"""The push intake: the ref namespace Git receives a push into before the host publishes it.

Git writes the pushed refs under `refs/namespaces/q/`; `GitRepositoryHost` reads what landed
there and moves the accepted branches itself. Each function works on one opened store and
blocks; the host calls it in a worker thread.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.versioning.ports import ReferenceName, ReferenceUpdate
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.git_host.model import RefUpdateRequest
    from dmw.content.versioning.ports import VersionStore

INTAKE_NAMESPACE: Final = "q"
"""Pushes land under `refs/namespaces/q/` and are moved by the host, never by Git."""
INTAKE_PREFIX: Final = f"refs/namespaces/{INTAKE_NAMESPACE}/"
HEADS: Final = "refs/heads/"


def intake_reference(name: ReferenceName) -> ReferenceName:
    return ReferenceName(f"{INTAKE_PREFIX}{name}")


def unstorable_references(
    store: VersionStore, published: Mapping[ReferenceName, ReferenceName]
) -> dict[str, str]:
    """The pushed refs (mapped to where they would be published) the store cannot hold,
    under the intake namespace or where published, with the reason. Asked before Git
    receives, because Git writes refs the store may refuse."""
    return {
        str(pushed): "The server cannot store a branch under this name."
        for pushed, target in published.items()
        if not (
            store.can_hold_reference(intake_reference(pushed)) and store.can_hold_reference(target)
        )
    }


def received_updates(
    store: VersionStore, pushed: Sequence[RefUpdateRequest]
) -> list[RefUpdateRequest]:
    """The pushed ref moves Git applied in the intake namespace. Only what the client asked
    for: a ref missing from the intake is never read as a deletion."""
    return [
        request
        for request in pushed
        if store.read_reference(intake_reference(request.ref)) == request.new
    ]


def reset_intake(store: VersionStore) -> None:
    """Empty the intake namespace, then copy the accepted branches into it, so Git
    advertises them and a client can send a thin pack. Raises `UnreadableReferencesError`,
    before Git receives anything, if the store cannot list either namespace."""
    clear_intake(store)
    copies = [
        ReferenceUpdate(intake_reference(name), None, head)
        for name, head in store.list_references(HEADS).items()
    ]
    if copies:
        store.update_references(copies)


def clear_intake(store: VersionStore) -> None:
    leftovers = [
        ReferenceUpdate(name, head, None)
        for name, head in store.list_references(INTAKE_PREFIX).items()
    ]
    if leftovers:
        store.update_references(leftovers)


def branch_reference_or_invalid(branch: str) -> ReferenceName:
    try:
        return branch_reference(branch)
    except DmwError as error:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A branch name is made of plain names.",
            details={"field": "branches", "rule": "branch_names"},
            cause=error,
        ) from error


def object_problem(
    store: VersionStore, request: RefUpdateRequest, *, require_fast_forward: bool
) -> str | None:
    """Why the pushed head cannot be published, or `None`."""
    if request.new is None:
        return None if request.expected is not None else "There is nothing to delete."
    if store.commit_summary(request.new) is None:
        return "The pushed commit was not received."
    if (
        require_fast_forward
        and request.expected is not None
        and store.merge_base(request.expected, request.new) != request.expected
    ):
        return "This push is not a fast-forward of the branch."
    return None
