"""`AccessRequestService`: asking for a permission one lacks, and deciding on it (GS-8;
Johannes, 1 Nov: "one unified way … turned on/off as a feature by just switching a single
boolean").

A request goes to whoever may grant it (`access_remedies`). Granting puts the person into a
group the decider chooses among the ones offered, through `GroupMemberService.add_member`,
so every check of adding a member holds. Asking needs the installation's `access_requests`;
deciding on waiting requests doesn't.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.access_remedies import (
    Offer,
    Person,
    giving_groups,
    lacks,
    offered_groups,
    reads_project,
    remedy,
)
from dmw.accounts.domain.access_requests import (
    ACCESS_REQUEST_LIFETIME,
    ACCESS_REQUEST_STATE_MACHINE,
    AccessRequest,
    AccessRequestEvent,
    AccessRequestState,
)
from dmw.accounts.domain.identifiers import AccessRequestId
from dmw.accounts.domain.permission_sets import PROJECT_PERMISSIONS, Grant, Permission
from dmw.accounts.domain.permissions import Action
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.accounts.domain.access_requests import RequestReason
    from dmw.accounts.domain.assessment import ProjectFacts
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.projects import Project
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_groups.members import GroupMemberService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.ids import ProjectId, UserId


OWN_REQUESTS_SHOWN: Final = 50
"""The person's latest requests that their list shows."""


@dataclass(frozen=True, slots=True, kw_only=True)
class DecidableRequest:
    """A waiting request, as someone who may grant it sees it."""

    request: AccessRequest
    requester_name: str
    offers: tuple[Offer, ...]
    """The groups this decider may put the person into, the one that adds least first."""
    group_names: Mapping[GroupId, str]
    """The names of the offered groups."""


@dataclass(frozen=True, slots=True, kw_only=True)
class WaitingScope:
    """A scope where requests the person may grant wait: a project, or the installation."""

    project_id: ProjectId | None
    project_name: str | None
    """The project's name; `None` for the installation."""
    waiting: int


@dataclass(frozen=True, slots=True, kw_only=True)
class _Decidable:
    requests: list[DecidableRequest]
    state: PermissionState | None
    """The permission state they were decided over; `None` when nothing waited."""
    projects: Mapping[ProjectId, tuple[Project, ProjectFacts]]


@final
class AccessRequestService:
    __slots__ = ("_access", "_clock", "_installed", "_members", "_reader", "_storage")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        reader: PermissionReader,
        access: AccessControl,
        members: GroupMemberService,
        installed: InstalledSettings,
        clock: Clock,
    ) -> None:
        self._storage = storage
        self._reader = reader
        self._access = access
        self._members = members
        self._installed = installed
        self._clock = clock

    async def ask(
        self,
        principal: Principal,
        project_id: ProjectId | None,
        grant: Grant,
        reason: RequestReason,
    ) -> AccessRequest:
        """Ask for `grant` in the project, or at the installation. Only what the person lacks,
        what someone could grant, and in a project they can't read only View."""
        if not (await self._installed.current()).access_requests:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Requests for access are switched off here.",
                details={"reason": "access_requests_off"},
            )
        _check_scope(grant, project_id)
        facts = await self._facts(project_id)
        if facts is not None and facts.state is not ProjectState.ACTIVE:
            raise not_found(ResourceKindName.PROJECT, "This project was deleted.")
        state = await self._reader.whole()
        person = _person(principal)
        if (
            facts is not None
            and grant != Grant(Permission.VIEW)
            and not reads_project(state, person, facts)
        ):
            raise invalid_value(
                field="needs", rule="view_first", message="Ask to see the project first."
            )
        if not lacks(state, person, grant, facts):
            raise invalid_value(field="needs", rule="held", message="You hold this already.")
        found = remedy(
            state,
            grant,
            project=facts,
            requester=principal.user_id,
            deciders=await self._deciders(),
            named=False,
            requests_on=True,
        )
        if not found.can_request:
            raise invalid_value(
                field="needs", rule="nobody_decides", message="Nobody here can grant this."
            )
        now = self._clock.now()
        await self._store_expiry_of_pending(principal.user_id, project_id, grant, now)
        request = AccessRequest(
            id=AccessRequestId.generate(),
            requester=principal.user_id,
            project_id=project_id,
            grant=grant,
            reason=reason,
            stored_state=AccessRequestState.PENDING,
            requested_at=now,
            expires_at=now + ACCESS_REQUEST_LIFETIME,
        )
        if not await self._storage.access_requests.insert(request):
            raise already_exists(
                ResourceKindName.ACCESS_REQUEST, "You asked for this already; it is waiting."
            )
        return request

    async def own(self, principal: Principal) -> list[AccessRequest]:
        """The person's latest requests, newest first."""
        return await self._storage.access_requests.list_by_requester(
            principal.user_id, limit=OWN_REQUESTS_SHOWN
        )

    async def decidable(
        self, principal: Principal, project_id: ProjectId | None
    ) -> list[DecidableRequest]:
        """The waiting requests in the project, or at the installation, that the person may
        grant, oldest first; none in a project that is missing or not active (GS-6)."""
        pending = await self._storage.access_requests.list_stored_pending([project_id])
        return (await self._decidable_among(principal, pending)).requests

    async def waiting_scopes(self, principal: Principal) -> list[WaitingScope]:
        """Every scope where requests the person may grant wait (`decidable`), the one with
        the oldest request first. A project the person can't read is left out: it is named
        only to someone who may open it, and no screen they may open lists its requests."""
        pending = await self._storage.access_requests.list_every_stored_pending()
        found = await self._decidable_among(principal, pending)
        if found.state is None:
            return []
        counts: dict[ProjectId | None, int] = {}
        for decidable in found.requests:
            scope = decidable.request.project_id
            counts[scope] = counts.get(scope, 0) + 1
        scopes = []
        for scope, waiting in counts.items():
            if scope is None:
                scopes.append(WaitingScope(project_id=None, project_name=None, waiting=waiting))
                continue
            project, facts = found.projects[scope]
            if reads_project(found.state, _person(principal), facts):
                scopes.append(
                    WaitingScope(project_id=scope, project_name=project.name.text, waiting=waiting)
                )
        return scopes

    async def _decidable_among(
        self, principal: Principal, pending: list[AccessRequest]
    ) -> _Decidable:
        """Of the stored-pending requests, the waiting ones the person may grant, in their
        order, read over one permission state."""
        now = self._clock.now()
        waiting = [
            request
            for request in pending
            if request.observed_state(now) is AccessRequestState.PENDING
            and request.requester != principal.user_id
        ]
        if not waiting:
            return _Decidable(requests=[], state=None, projects={})
        state = await self._reader.whole()
        projects = await self._open_projects({request.project_id for request in waiting})
        names = await self._storage.users.find_by_ids(request.requester for request in waiting)
        decidable = []
        for request in waiting:
            scope = request.project_id
            if scope is not None and scope not in projects:
                continue
            facts = projects[scope][1] if scope is not None else None
            offers = _offers(state, request, facts, principal)
            requester = names.get(request.requester)
            if offers and requester is not None:
                decidable.append(
                    DecidableRequest(
                        request=request,
                        requester_name=requester.display_name.text,
                        offers=offers,
                        group_names={
                            offer.group_id: state.groups[offer.group_id].name.text
                            for offer in offers
                        },
                    )
                )
        return _Decidable(requests=decidable, state=state, projects=projects)

    async def _open_projects(
        self, scopes: set[ProjectId | None]
    ) -> dict[ProjectId, tuple[Project, ProjectFacts]]:
        """The active projects among `scopes`: one missing or not active has no request to
        decide (GS-6), and a restore brings its requests back."""
        projects = {}
        for project_id in scopes:
            if project_id is None:
                continue
            project = await self._storage.projects.find_by_id(project_id)
            if project is not None and project.state is ProjectState.ACTIVE:
                projects[project_id] = (project, await self._access.project_facts(project_id))
        return projects

    async def grant(
        self, principal: Principal, request_id: AccessRequestId, group_id: GroupId
    ) -> AccessRequest:
        """Grant the request by putting the person into `group_id`, one of the groups
        offered to this decider. The person joins first, while the request still holds its
        pending place; it is marked granted once they are in. If joining failed after the
        membership was written, they are in, and the request is granted all the same."""
        request = await self._existing(request_id)
        ACCESS_REQUEST_STATE_MACHINE.apply(
            request.observed_state(self._clock.now()), AccessRequestEvent.GRANT
        )
        offers = _offers(
            await self._reader.whole(), request, await self._facts(request.project_id), principal
        )
        if group_id not in {offer.group_id for offer in offers}:
            raise _not_offered()
        try:
            await self._members.add_member(principal, group_id, request.requester)
        except DmwError:
            if group_id not in await self._storage.group_members.groups_of(request.requester):
                raise
        try:
            await self._transition(request, AccessRequestEvent.GRANT, principal, group_id)
        except DmwError as lost:
            # Someone decided, or the person withdrew, while they were being put in: they are
            # in the group, which this decider may decide on their own; say so (Sol R3, N1).
            raise DmwError(
                lost.code,
                f"{lost.message} The person is in the group now; take them out if that "
                "isn't wanted.",
                details={**lost.details, "joined_group": str(group_id)},
                cause=lost,
            ) from lost
        return await self._existing(request_id)

    async def decline(self, principal: Principal, request_id: AccessRequestId) -> AccessRequest:
        """Turn the request down; whoever may grant it may."""
        request = await self._existing(request_id)
        if not _offers(
            await self._reader.whole(), request, await self._facts(request.project_id), principal
        ):
            raise _not_offered()
        await self._transition(request, AccessRequestEvent.DECLINE, principal)
        return await self._existing(request_id)

    async def withdraw(self, principal: Principal, request_id: AccessRequestId) -> AccessRequest:
        """Take one's own request back."""
        request = await self._existing(request_id)
        if request.requester != principal.user_id:
            raise not_found(ResourceKindName.ACCESS_REQUEST, "No request of yours has this ID.")
        await self._transition(request, AccessRequestEvent.WITHDRAW, principal)
        return await self._existing(request_id)

    async def _transition(
        self,
        request: AccessRequest,
        event: AccessRequestEvent,
        principal: Principal,
        group_id: GroupId | None = None,
    ) -> None:
        now = self._clock.now()
        target = ACCESS_REQUEST_STATE_MACHINE.apply(request.observed_state(now), event)
        if not await self._storage.access_requests.finish_pending(
            request.id,
            target=target,
            now=now,
            decided_by=principal.user_id,
            granted_through=group_id,
        ):
            current = await self._existing(request.id)
            raise lost_transition_error(
                ACCESS_REQUEST_STATE_MACHINE, current.observed_state(now), event
            )

    async def _store_expiry_of_pending(
        self, requester: UserId, project_id: ProjectId | None, grant: Grant, now: datetime
    ) -> None:
        """An expired request still holds the one-pending index; store its expiry first."""
        pending = await self._storage.access_requests.find_stored_pending(
            requester, project_id, grant
        )
        if pending is not None and pending.observed_state(now) is AccessRequestState.EXPIRED:
            await self._storage.access_requests.finish_pending(
                pending.id, target=AccessRequestState.EXPIRED, now=now, decided_by=None
            )

    async def _existing(self, request_id: AccessRequestId) -> AccessRequest:
        request = await self._storage.access_requests.find_by_id(request_id)
        if request is None:
            raise not_found(ResourceKindName.ACCESS_REQUEST, "No request has this ID.")
        return request

    async def _facts(self, project_id: ProjectId | None) -> ProjectFacts | None:
        if project_id is None:
            return None
        await existing_project(self._storage.projects, project_id)
        return await self._access.project_facts(project_id)

    async def _deciders(self) -> list[Person]:
        return [
            Person(user_id=user.id, administrator=user.account_role is AccountRole.ADMINISTRATOR)
            for user in await self._storage.users.list_joinable()
        ]


def _offers(
    state: PermissionState,
    request: AccessRequest,
    facts: ProjectFacts | None,
    principal: Principal,
) -> tuple[Offer, ...]:
    if request.requester == principal.user_id:
        return ()
    return offered_groups(
        state,
        giving_groups(state, request.grant, request.project_id),
        project=facts,
        requester=request.requester,
        decider=_person(principal),
    )


def _person(principal: Principal) -> Person:
    return Person(
        user_id=principal.user_id,
        administrator=principal.account_role is AccountRole.ADMINISTRATOR,
    )


def _check_scope(grant: Grant, project_id: ProjectId | None) -> None:
    """A project permission is asked for in a project, any other at the installation."""
    if (grant.permission in PROJECT_PERMISSIONS) is (project_id is None):
        raise invalid_value(
            field="needs",
            rule="scope",
            message="A project permission is asked for in a project, any other at the "
            "installation.",
        )


def _not_offered() -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "You may not grant this request this way.",
        details={"action": Action.MANAGE_MEMBERS.value, "reason": "not_offered"},
    )
