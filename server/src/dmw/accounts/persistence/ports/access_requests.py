"""The port of requests for access (GS-8)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from dmw.accounts.domain.access_requests import AccessRequest, AccessRequestState
    from dmw.accounts.domain.identifiers import AccessRequestId, GroupId
    from dmw.accounts.domain.permission_sets import Grant
    from dmw.kernel.ids import ProjectId, UserId


class AccessRequestRecords(Protocol):
    async def insert(self, request: AccessRequest) -> bool:
        """True if written; false if the person has a stored-pending request for the same
        permission in the same scope."""
        ...

    async def find_by_id(self, request_id: AccessRequestId) -> AccessRequest | None: ...

    async def find_stored_pending(
        self, requester: UserId, project_id: ProjectId | None, grant: Grant
    ) -> AccessRequest | None: ...

    async def list_stored_pending(
        self, project_ids: Iterable[ProjectId | None]
    ) -> list[AccessRequest]:
        """The stored-pending requests in these scopes (None: the installation's), oldest
        first."""
        ...

    async def list_by_requester(self, requester: UserId, *, limit: int) -> list[AccessRequest]:
        """The person's requests, newest first."""
        ...

    async def finish_pending(
        self,
        request_id: AccessRequestId,
        *,
        target: AccessRequestState,
        now: datetime,
        decided_by: UserId | None,
        granted_through: GroupId | None = None,
    ) -> bool:
        """Store a transition out of pending; of concurrent calls, at most one succeeds."""
        ...

    async def reopen(self, request_id: AccessRequestId, *, decided_by: UserId) -> bool:
        """Undo a grant whose joining failed: back to pending, if it is still that grant."""
        ...

    async def delete_all_in(self, project_id: ProjectId) -> int: ...
