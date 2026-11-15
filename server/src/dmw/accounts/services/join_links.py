"""`JoinLinkService`: shareable links into a project's group (#192.2; Johannes, 13 Nov: "Yes, we
should have sth like github here for managing those too to be able to revoke later").

Whoever manages a project's people makes a link into one of its groups they may give, with an
expiry and a limit of uses; they see the project's links and revoke one at once. Whoever holds a
link and is signed in joins the group through it: the same addition as putting a person in
(`GroupMemberService.check_addition`), with the maker's authority as it is at that moment, so a
link gives nothing its group and its maker could not give. Revocation, expiry and the limit are
checked by one conditional write when joining. The secret is shown once and stored only as its
SHA-256, as invitations' are; looking it up counts against the client's address with the
sign-in backoff, so guessing is throttled as passwords are. Making, using and revoking a link is
in the project's permission history.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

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
from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.permissions import Action, Principal, ProjectResource
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.accounts.services.invitation_authority import InvitationAuthority
from dmw.accounts.services.permission_groups.guard import group_not_found, group_record
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    existing_project,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.join_links import JoinLinkTerms
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.login_throttle import LoginThrottle
    from dmw.accounts.services.permission_groups.members import GroupMemberService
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
        await self._record(link, group, PermissionChange.JOIN_LINK_MADE, principal)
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
        # A link into a group removed since is revoked all the same; its history line went with
        # the group's removal.
        for group in await self._storage.groups.list_by_ids({link.group_id}):
            await self._record(link, group, PermissionChange.JOIN_LINK_REVOKED, principal)
        return await self._existing(link.id)

    async def preview(
        self, secret: SecretToken, address: ClientAddress
    ) -> JoinLinkOffer | JoinLinkState:
        """What an active link offers its holder: the project, the group and its maker. A
        revoked, expired or used-up one tells only its state."""
        link = await self._held(secret, address)
        state = link.observed_state(self._clock.now())
        if state is not JoinLinkState.ACTIVE:
            return state
        project = await existing_project(self._storage.projects, link.project_id)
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
        """Put the signed-in account into the link's group. The link must be active now, and
        its maker still allowed to put them in; then one conditional write counts the use."""
        link = await self._held(secret, address)
        now = self._clock.now()
        JOIN_LINK_STATE_MACHINE.apply(link.observed_state(now), JoinLinkEvent.USE)
        maker = await self._maker(link)
        try:
            addition = await self._members.check_addition(maker, link.group_id, principal.user_id)
        except DmwError as error:
            # The maker's rank or grants no longer cover the group: the link gives nothing then.
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            raise _maker_may_no_longer_add() from error
        if not await self._storage.join_links.use(link, now=now):
            current = await self._existing(link.id)
            raise lost_transition_error(
                JOIN_LINK_STATE_MACHINE, current.observed_state(now), JoinLinkEvent.USE
            )
        try:
            await self._members.apply_addition(addition, join_link=link.id)
        except DmwError:
            _logger.exception(
                "A join link's use was counted, but its member was not added",
                extra=log_fields(join_link_id=str(link.id)),
            )
            raise
        return link

    async def _held(self, secret: SecretToken, address: ClientAddress) -> JoinLink:
        """The link with this secret. Each unknown secret counts against the client's address,
        with the sign-in backoff; a locked address is refused before any lookup."""
        self._throttle.check_address(address)
        link = (
            await self._storage.join_links.find_by_token_digest(secret.digest())
            if secret.has_purpose(TokenPurpose.JOIN_LINK)
            else None
        )
        if link is None:
            self._throttle.record_address_failure(address)
            raise not_found(ResourceKindName.JOIN_LINK, "No join link has this secret.")
        return link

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
        self, link: JoinLink, group: Group, change: PermissionChange, principal: Principal
    ) -> None:
        await self._history.group_recorded(
            link.project_id,
            change,
            replace(group_record(group), join_link_id=link.id),
            actor=principal.user_id,
        )


def _maker_may_no_longer_add() -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "Whoever made this link may no longer add people to its group. Ask for a new link.",
        details={"reason": "maker_authority"},
    )
