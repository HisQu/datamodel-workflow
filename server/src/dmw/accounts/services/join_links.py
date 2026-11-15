"""`JoinLinkService`: shareable links into a project's group (#192.2; Johannes, 13 Nov: "Yes, we
should have sth like github here for managing those too to be able to revoke later").

Whoever manages a project's people makes a link into one of its groups they may give, with an
expiry and a limit of uses; they see the project's links and revoke one at once. Whoever holds a
link and is signed in joins the group through it: the same addition as putting a person in
(`GroupMemberService.check_addition`), with the maker's authority as it is at that moment, so a
link gives nothing its group and its maker could not give. Revocation, expiry and the limit are
ordered against joining by conditional writes on the link: a join is final only once one of them
admits it while the link still holds. The secret is shown once and stored only as its
SHA-256, as invitations' are; looking it up counts against the client's address with the
sign-in backoff, so guessing is throttled as passwords are. Making, using and revoking a link is
in the project's permission history.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, NoReturn, final

from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import JoinLinkId
from dmw.accounts.domain.invitations import InvitedMembership
from dmw.accounts.domain.join_links import (
    JOIN_LINK_STATE_MACHINE,
    JoinLink,
    JoinLinkEvent,
    JoinLinkOffer,
    JoinLinkState,
    ListedJoinLink,
)
from dmw.accounts.domain.permission_history import GroupChangeRecord, PermissionChange
from dmw.accounts.domain.permissions import Action, Principal, ProjectResource
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.accounts.services.invitation_authority import InvitationAuthority
from dmw.accounts.services.permission_groups.guard import (
    already_member,
    group_not_found,
    group_record,
)
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.join_links import JoinLinkTerms
    from dmw.accounts.domain.projects import Project
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.login_throttle import LoginThrottle
    from dmw.accounts.services.permission_groups.members import (
        GroupMemberService,
        MemberAddition,
    )
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.accounts.services.request_throttle import ClientAddress
    from dmw.kernel.ids import ProjectId

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True, kw_only=True)
class IssuedJoinLink:
    """A new link, as the Access page lists it, and its secret. The secret is shown once."""

    listed: ListedJoinLink
    secret: SecretToken


@final
class JoinLinkService:
    __slots__ = ("_access", "_authority", "_clock", "_history", "_members", "_storage", "_throttle")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        reader: PermissionReader,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        members: GroupMemberService,
        throttle: LoginThrottle,
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history
        self._members = members
        self._throttle = throttle
        self._authority = InvitationAuthority(storage=storage, reader=reader, access=access)

    async def make(
        self, principal: Principal, project_id: ProjectId, terms: JoinLinkTerms
    ) -> IssuedJoinLink:
        """A link into one of the project's own groups, which `principal` may manage and give,
        as an invitation into it needs (GS-7)."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        group = await self._project_group(project_id, terms.group_id)
        membership = InvitedMembership(project_id)
        await self._authority.require_may_manage(
            principal, AccountRole.MEMBER, membership, (group.id,)
        )
        await self._authority.require_may_give(
            principal, AccountRole.MEMBER, membership, (group.id,)
        )
        now = self._clock.now()
        secret = SecretToken.issue(TokenPurpose.JOIN_LINK)
        link = JoinLink(
            id=JoinLinkId.generate(),
            project_id=project_id,
            group_id=group.id,
            made_by=principal.user_id,
            made_at=now,
            expires_at=now + terms.lifetime,
            maximum_uses=terms.maximum_uses,
            uses=0,
            revoked_by=None,
            revoked_at=None,
        )
        await self._storage.join_links.insert(link, secret.digest())
        await self._record(link, group_record(group), PermissionChange.JOIN_LINK_MADE, principal)
        maker = await self._storage.users.find_by_id(principal.user_id)
        listed = ListedJoinLink(
            link=link,
            made_by=str(maker.display_name) if maker is not None else "",
            group_name=group.name.text,
        )
        return IssuedJoinLink(listed=listed, secret=secret)

    async def list_links(self, principal: Principal, project_id: ProjectId) -> list[ListedJoinLink]:
        """The project's links, newest first, with their makers' and groups' names."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        links = await self._storage.join_links.list_for(project_id)
        makers = await self._storage.users.find_by_ids(link.made_by for link in links)
        groups = {
            group.id: group
            for group in await self._storage.groups.list_by_ids({link.group_id for link in links})
        }
        return [
            ListedJoinLink(
                link=link,
                made_by=str(maker.display_name)
                if (maker := makers.get(link.made_by)) is not None
                else "",
                group_name=group.name.text
                if (group := groups.get(link.group_id)) is not None
                else "",
            )
            for link in links
        ]

    async def revoke(self, principal: Principal, link_id: JoinLinkId) -> JoinLink:
        """Revoke an active link at once; whoever manages the project's people may, whoever
        made it."""
        link = await self._existing(link_id)
        await self._access.require(
            principal, Action.MANAGE_MEMBERS, ProjectResource(link.project_id)
        )
        now = self._clock.now()
        JOIN_LINK_STATE_MACHINE.apply(link.observed_state(now), JoinLinkEvent.REVOKE)
        if not await self._storage.join_links.revoke(link.id, by=principal.user_id, now=now):
            current = await self._existing(link.id)
            raise lost_transition_error(
                JOIN_LINK_STATE_MACHINE, current.observed_state(now), JoinLinkEvent.REVOKE
            )
        # A link into a group removed since is recorded by the group's identity alone.
        groups = await self._storage.groups.list_by_ids({link.group_id})
        record = (
            group_record(groups[0])
            if groups
            else GroupChangeRecord(group_id=link.group_id, group_name="")
        )
        await self._record(link, record, PermissionChange.JOIN_LINK_REVOKED, principal)
        return await self._existing(link.id)

    async def preview(
        self, secret: SecretToken, address: ClientAddress
    ) -> JoinLinkOffer | JoinLinkState:
        """What an active link offers its holder: the project, the group and its maker. A
        revoked, expired or used-up one tells only its state, and counts as a failed attempt."""
        async with self._admission(address) as refusals:
            link, project = await self._held(secret)
            state = link.observed_state(self._clock.now())
            if state is not JoinLinkState.ACTIVE:
                refusals.count()
                return state
            group = await self._project_group(link.project_id, link.group_id)
            maker = await self._storage.users.find_by_id(link.made_by)
            return JoinLinkOffer(
                link=link,
                project_name=str(project.name),
                group_name=group.name.text,
                made_by=str(maker.display_name) if maker is not None else "",
            )

    async def join(
        self, principal: Principal, secret: SecretToken, address: ClientAddress
    ) -> JoinLink:
        """Put the signed-in account into the link's group, as accepting an invitation is
        ordered (`InvitationService.accept`), since MongoDB runs without transactions here.

        1. One conditional write reserves a use for this account: only while the link is
           unrevoked, unexpired, has a use left and the account holds none, so concurrent joins
           never exceed the limit and one account takes one use.
        2. The addition is checked with the maker's account and authority as they are now, as
           putting a person in is (`GroupMemberService`).
        3. One conditional write makes the join final, only while the link is still unrevoked
           and unexpired: the commit point. Revoking writes the same document, so whichever
           comes first wins; a join it beats admits nobody. Up to here a refusal or failure
           gives the reserved use back.
        4. The membership is written. Only a definite non-write, the person having been put in
           meanwhile, gives the use back; a write that fails may have reached the database, so
           its use stays spent, as does one whose history write fails after it."""
        async with self._admission(address):
            link, _ = await self._held(secret)
            JOIN_LINK_STATE_MACHINE.apply(link.observed_state(self._clock.now()), JoinLinkEvent.USE)
            if not await self._storage.join_links.reserve(
                link, principal.user_id, now=self._clock.now()
            ):
                await self._refuse_lost_reservation(link, principal)
            addition = await self._admitted(link, principal)
            try:
                written = await self._members.write_addition(addition)
            except Exception:
                _logger.exception(
                    "A join through a link was admitted, but its membership may not be written; "
                    "add the person by hand if they are missing",
                    extra=log_fields(join_link_id=str(link.id)),
                )
                raise
            if not written:
                await self._give_back(link, principal, admitted=True)
                raise already_member()
            await self._members.record_addition(addition, join_link=link.id)
            return link

    async def _admitted(self, link: JoinLink, principal: Principal) -> MemberAddition:
        """Check the reserved join, then make it final (steps 2 and 3 of `join`). Nothing is
        written before the commit point, so any refusal or failure gives the reservation back;
        if the commit point was written after all, the reservation is gone and nothing is."""
        try:
            addition = await self._checked_addition(link, principal)
            await self._admit(link, principal)
        except Exception:
            await self._give_back(link, principal, admitted=False)
            raise
        return addition

    async def _admit(self, link: JoinLink, principal: Principal) -> None:
        """The commit point; a revocation or expiry written first refuses it, as of now."""
        now = self._clock.now()
        if not await self._storage.join_links.admit(link.id, principal.user_id, now=now):
            current = await self._existing(link.id)
            raise lost_transition_error(
                JOIN_LINK_STATE_MACHINE, current.observed_state(now), JoinLinkEvent.USE
            )

    async def _give_back(self, link: JoinLink, principal: Principal, *, admitted: bool) -> None:
        links = self._storage.join_links
        release = links.release_admission if admitted else links.release_reservation
        if not await release(link.id, principal.user_id):
            _logger.error(
                "A join link's use could not be given back",
                extra=log_fields(join_link_id=str(link.id), admitted=admitted),
            )

    async def _checked_addition(self, link: JoinLink, principal: Principal) -> MemberAddition:
        """The joiner's addition by the maker, as the maker's account and rights are now."""
        maker = await self._maker(link)
        try:
            return await self._members.check_addition(maker, link.group_id, principal.user_id)
        except DmwError as error:
            # The maker's rank or grants no longer cover the group: it gives nothing then.
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            raise _maker_may_no_longer_add() from error

    async def _refuse_lost_reservation(self, link: JoinLink, principal: Principal) -> NoReturn:
        """The reservation found the link changed: say why, as of now."""
        current = await self._existing(link.id)
        if principal.user_id in current.reserved | current.joined:
            raise already_member()
        raise lost_transition_error(
            JOIN_LINK_STATE_MACHINE, current.observed_state(self._clock.now()), JoinLinkEvent.USE
        )

    @asynccontextmanager
    async def _admission(self, address: ClientAddress) -> AsyncIterator[_Refusals]:
        """Sign-in's backoff for this address: refused while locked; every refusal (an unknown
        secret, a link that admits nobody, a refused join) counts. Admissions don't count, so
        many people joining from one network through a real link are never held up."""
        self._throttle.check_address(address)
        refusals = _Refusals(self._throttle, address)
        try:
            yield refusals
        except DmwError as error:
            if error.code is not ErrorCode.RATE_LIMITED:
                refusals.count()
            raise

    async def _held(self, secret: SecretToken) -> tuple[JoinLink, Project]:
        """The link with this secret, into an active project; a deleted project's links don't
        say what they offered (F121)."""
        link = (
            await self._storage.join_links.find_by_token_digest(secret.digest())
            if secret.has_purpose(TokenPurpose.JOIN_LINK)
            else None
        )
        project = (
            await self._storage.projects.find_by_id(link.project_id) if link is not None else None
        )
        if link is None or project is None or project.state is not ProjectState.ACTIVE:
            raise not_found(ResourceKindName.JOIN_LINK, "No join link has this secret.")
        return link, project

    async def _maker(self, link: JoinLink) -> Principal:
        """The maker, who must still be active; their rights are checked with the addition."""
        maker = await self._storage.users.find_by_id(link.made_by)
        if maker is None or maker.state is not AccountState.ACTIVE:
            raise _maker_may_no_longer_add()
        return Principal(user_id=maker.id, account_role=maker.account_role)

    async def _project_group(self, project_id: ProjectId, group_id: GroupId) -> Group:
        """One of the project's own groups; not an installation group it includes."""
        groups = await self._storage.groups.list_by_ids({group_id})
        if not groups or groups[0].project_id != project_id:
            raise group_not_found()
        return groups[0]

    async def _existing(self, link_id: JoinLinkId) -> JoinLink:
        link = await self._storage.join_links.find_by_id(link_id)
        if link is None:
            raise not_found(ResourceKindName.JOIN_LINK, "No join link has this ID.")
        return link

    async def _record(
        self,
        link: JoinLink,
        record: GroupChangeRecord,
        change: PermissionChange,
        principal: Principal,
    ) -> None:
        await self._history.group_recorded(
            link.project_id, change, replace(record, join_link_id=link.id), actor=principal.user_id
        )


@dataclass(frozen=True, slots=True)
class _Refusals:
    """Counts a refused secret lookup against its address."""

    throttle: LoginThrottle
    address: ClientAddress

    def count(self) -> None:
        self.throttle.record_address_failure(self.address)


def _maker_may_no_longer_add() -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "Whoever made this link may no longer add people to its group. Ask for a new link.",
        details={"reason": "maker_authority"},
    )
