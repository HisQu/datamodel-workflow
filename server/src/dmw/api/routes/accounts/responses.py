"""Response bodies of the accounts routes, built from domain records.

Identifiers are canonical strings; states are the states observed now, so an invitation
past its expiry shows as `expired` even before that is stored.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import (
    AccountRole,
    AccountState,
    AccountWait,
    Action,
    InvitationState,
    ProjectRole,
    SessionTransport,
    csrf_token_for,
)
from dmw.api.dmw_library import DmwLibraryState

if TYPE_CHECKING:
    from dmw.accounts import (
        AcceptedInvitation,
        AccessSource,
        AccountStateChange,
        AccountSuggestion,
        CuratorAssignment,
        Invitation,
        InvitationOffer,
        InvitationPreview,
        IssuedInvitation,
        PersonAccess,
        PersonHolding,
        Project,
        ProjectMember,
        ProjectOverview,
        SecretToken,
        Session,
        StartedSession,
        User,
    )
    from dmw.api.dmw_library import ProjectBasis


class ResponseBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class UserBody(ResponseBody):
    id: str
    email: str
    display_name: str
    account_role: AccountRole
    state: AccountState
    created_at: datetime
    invited: bool
    """A seed's passwordless placeholder for a historical actor, not a real sign-up."""

    @classmethod
    def of(cls, user: User) -> UserBody:
        return cls(
            id=str(user.id),
            email=str(user.email),
            display_name=str(user.display_name),
            account_role=user.account_role,
            state=user.state,
            created_at=user.created_at,
            invited=user.invited,
        )


class AccountPermissionEvent(ResponseBody):
    """An installation permission transition in the same append-only history."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID
    actor: uuid.UUID
    at: datetime
    previous_state: AccountState | None
    state: AccountState
    change: str = "account_state_changed"

    @classmethod
    def of(cls, change: AccountStateChange) -> AccountPermissionEvent:
        return cls(
            id=change.id.value,
            user_id=change.user_id.value,
            actor=change.actor.value,
            at=change.at,
            previous_state=change.previous_state,
            state=change.state,
        )


class FirstAdministratorStatusBody(ResponseBody):
    setup_open: bool


class SessionBody(ResponseBody):
    user: UserBody
    transport: SessionTransport
    started_at: datetime
    expires_at: datetime
    csrf_token: str | None
    """For cookie sessions: send it as `X-CSRF-Token` on every unsafe request."""
    permitted_actions: list[Action]
    """The installation actions the user may take, such as `create_project`, for showing
    or hiding controls."""

    @classmethod
    def of(
        cls,
        session: Session,
        user: User,
        token: SecretToken,
        permitted_actions: frozenset[Action],
    ) -> SessionBody:
        return cls(
            user=UserBody.of(user),
            transport=session.transport,
            started_at=session.started_at,
            expires_at=session.expires_at,
            csrf_token=(
                csrf_token_for(token) if session.transport is SessionTransport.COOKIE else None
            ),
            permitted_actions=sorted(permitted_actions),
        )


class StartedSessionBody(ResponseBody):
    session: SessionBody
    session_token: str | None
    """For bearer sessions only, shown once. Cookie sessions get it as an HttpOnly cookie."""

    @classmethod
    def of(
        cls, started: StartedSession, permitted_actions: frozenset[Action]
    ) -> StartedSessionBody:
        is_bearer = started.session.transport is SessionTransport.BEARER
        return cls(
            session=SessionBody.of(started.session, started.user, started.token, permitted_actions),
            session_token=started.token.value if is_bearer else None,
        )


class InvitedMembershipResponseBody(ResponseBody):
    project_id: str
    role: ProjectRole


class InvitationResponseBody(ResponseBody):
    id: str
    email: str
    account_role: AccountRole
    membership: InvitedMembershipResponseBody | None
    state: InvitationState
    invited_by: str
    invited_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    group_ids: list[str] = Field(description="The groups the person joins once active (F133).")
    approves_account: bool = Field(
        description="An account administrator's invitation: the person waits for no approval."
    )

    @classmethod
    def of(cls, invitation: Invitation, *, now: datetime) -> InvitationResponseBody:
        membership = invitation.membership
        return cls(
            id=str(invitation.id),
            email=str(invitation.email),
            account_role=invitation.account_role,
            membership=(
                InvitedMembershipResponseBody(
                    project_id=str(membership.project_id), role=membership.role
                )
                if membership is not None
                else None
            ),
            state=invitation.observed_state(now),
            invited_by=str(invitation.invited_by),
            invited_at=invitation.invited_at,
            expires_at=invitation.expires_at,
            finished_at=invitation.finished_at,
            group_ids=sorted(str(group) for group in invitation.group_ids),
            approves_account=invitation.approves_account,
        )


class InvitationOfferBody(InvitationResponseBody):
    """An invitation with the names of what it offers (F133)."""

    invited_by_name: str = Field(description="Empty if the inviter's account is gone.")
    project_name: str | None
    group_names: list[str]
    needs_approval: bool = Field(
        description="The account it makes waits for an administrator (installation policy and "
        "who issued it)."
    )

    @classmethod
    def of_offer(cls, offer: InvitationOffer, *, now: datetime) -> InvitationOfferBody:
        return cls(
            **InvitationResponseBody.of(offer.invitation, now=now).model_dump(),
            invited_by_name=offer.invited_by,
            project_name=offer.project_name,
            group_names=list(offer.group_names),
            needs_approval=offer.needs_approval,
        )


class IssuedInvitationBody(ResponseBody):
    invitation: InvitationResponseBody
    acceptance_token: str
    """Shown once. Pass it to the invitee; DMW sends no email in the MVP."""

    @classmethod
    def of(cls, issued: IssuedInvitation, *, now: datetime) -> IssuedInvitationBody:
        return cls(
            invitation=InvitationResponseBody.of(issued.invitation, now=now),
            acceptance_token=issued.acceptance_token.value,
        )


class AcceptedInvitationBody(ResponseBody):
    user: UserBody
    membership: InvitedMembershipResponseBody | None
    waits_for: AccountWait | None = Field(
        description="What the new account waits for; None: it is active, sign in (F133)."
    )

    @classmethod
    def of(
        cls, accepted: AcceptedInvitation, *, waits_for: AccountWait | None
    ) -> AcceptedInvitationBody:
        membership = accepted.membership
        return cls(
            waits_for=waits_for,
            user=UserBody.of(accepted.user),
            membership=(
                InvitedMembershipResponseBody(
                    project_id=str(membership.project_id), role=membership.role
                )
                if membership is not None
                else None
            ),
        )


class ProjectBasisBody(ResponseBody):
    library_version: str = Field(
        description="The DMW library version the project pins: <collection id>@<commit>."
    )
    release: str | None = Field(
        description="The DMW process ontology release that version holds; null for a "
        "version older than its core module."
    )
    update_change_set_id: str | None = Field(
        description="The open change set that offers the newer DMW library; null if none waits."
    )

    @classmethod
    def of(cls, basis: ProjectBasis) -> ProjectBasisBody:
        return cls(
            library_version=str(basis.pinned),
            release=basis.release,
            update_change_set_id=None if basis.update is None else str(basis.update),
        )


class ProjectBody(ResponseBody):
    id: str
    name: str
    created_by: str
    created_at: datetime
    installation_owned: bool = Field(
        description='The installation\'s own project, "DMW", which holds the DMW library '
        "every project pins (ADR-0037)."
    )
    basis: ProjectBasisBody | None = Field(
        default=None,
        description="The DMW basis the project inherits, as its pins say (F63); null for the "
        "DMW project, a project that pins none, and outside the projects list.",
    )

    @classmethod
    def of(cls, project: Project, basis: ProjectBasis | None = None) -> ProjectBody:
        return cls(
            id=str(project.id),
            name=str(project.name),
            created_by=str(project.created_by),
            created_at=project.created_at,
            installation_owned=project.installation_owned,
            basis=None if basis is None else ProjectBasisBody.of(basis),
        )


class ProjectStartBody(ResponseBody):
    started_at: str = Field(
        description="The project content version the project started at, "
        "`<collection id>@<commit>`: its versions count from here, at 1.0.0."
    )


class DmwLibraryBody(ResponseBody):
    state: DmwLibraryState = Field(
        description="This start's library load: loading, installed, or failed. Installed is "
        "terminal; later reconciliation failures do not change it."
    )
    reason: str | None = Field(description="Why the load failed; null unless it failed.")
    project_id: str | None = Field(
        description="The DMW project, once this start has installed the library; null while "
        "it loads, if the load failed, or if the server ships none."
    )


class ProjectOverviewBody(ResponseBody):
    project: ProjectBody
    permitted_actions: list[Action]
    """The project actions the caller may take, for showing or hiding controls."""

    @classmethod
    def of(cls, overview: ProjectOverview) -> ProjectOverviewBody:
        return cls(
            project=ProjectBody.of(overview.project),
            permitted_actions=sorted(overview.permitted_actions),
        )


class MemberUserBody(ResponseBody):
    id: str
    email: str
    display_name: str


class ProjectMemberBody(ResponseBody):
    user: MemberUserBody
    role: ProjectRole
    last_project_administrator: bool

    @classmethod
    def of(cls, member: ProjectMember) -> ProjectMemberBody:
        return cls(
            user=MemberUserBody(
                id=str(member.user.id),
                email=str(member.user.email),
                display_name=str(member.user.display_name),
            ),
            role=member.role,
            last_project_administrator=member.last_project_administrator,
        )


class AccessSourceBody(ResponseBody):
    group_id: str
    name: str
    role: ProjectRole | None = Field(description="None: the group only curates here.")
    curated_kinds: list[str]

    @classmethod
    def of(cls, source: AccessSource) -> AccessSourceBody:
        return cls(
            group_id=str(source.group.id),
            name=source.group.name.text,
            role=source.role,
            curated_kinds=sorted(kind.name for kind in source.curated_kinds),
        )


class OfferedHoldingBody(ResponseBody):
    """What an invitation's account will hold in the invited project (F133)."""

    role: ProjectRole = Field(description="The strongest of the invitation's role and its groups'.")
    sources: list[AccessSourceBody] = Field(description="The groups that give a role or curation.")
    curated_kinds: list[str]

    @classmethod
    def of(cls, holding: PersonHolding) -> OfferedHoldingBody:
        return cls(
            role=holding.role,
            sources=[AccessSourceBody.of(source) for source in holding.sources],
            curated_kinds=sorted(kind.name for kind in holding.curated_kinds),
        )


class PreviewedInvitationBody(InvitationOfferBody):
    """An invitation as its link's holder sees it before accepting: what they get once active."""

    holding: OfferedHoldingBody | None = Field(description="None: the invitation names no project.")
    joins: list[str] = Field(description="Every group they join, the default ones included.")

    @classmethod
    def of_preview(cls, preview: InvitationPreview, *, now: datetime) -> PreviewedInvitationBody:
        offer = InvitationOfferBody.of_offer(preview.offer, now=now)
        return cls(
            **offer.model_dump(),
            holding=None if preview.holding is None else OfferedHoldingBody.of(preview.holding),
            joins=list(preview.joins),
        )


class PersonAccessBody(ResponseBody):
    """A person with access to the project: what they hold, from where, and what they may do
    there now (F133). The web app shows these as they come."""

    user: MemberUserBody
    role: ProjectRole = Field(description="The strongest of their own role and their groups'.")
    own_role: ProjectRole | None = Field(description="None: only groups give them access.")
    sources: list[AccessSourceBody] = Field(
        description="The groups reaching them that give a role or curation here."
    )
    curated_kinds: list[str] = Field(description="The kinds they curate, their own and groups'.")
    single_item_curations: int
    last_project_administrator: bool
    account_state: AccountState = Field(
        description="Anything but active: they hold their access and may do nothing until active."
    )
    waits_for: AccountWait | None = Field(description="What a pending account waits for.")
    actions: list[Action] = Field(description="What they may do in the project now.")

    @classmethod
    def of(cls, person: PersonAccess) -> PersonAccessBody:
        holding = person.holding
        return cls(
            user=MemberUserBody(
                id=str(person.user.id),
                email=str(person.user.email),
                display_name=str(person.user.display_name),
            ),
            role=holding.role,
            own_role=holding.own_role,
            sources=[AccessSourceBody.of(source) for source in holding.sources],
            curated_kinds=sorted(kind.name for kind in holding.curated_kinds),
            single_item_curations=holding.single_item_curations,
            last_project_administrator=holding.last_project_administrator,
            account_state=person.user.state,
            waits_for=person.waits_for,
            actions=sorted(person.actions),
        )


class AccountSuggestionBody(ResponseBody):
    """An account to add: its name and a masked email, never the address itself."""

    user_id: str
    display_name: str
    email_hint: str

    @classmethod
    def of(cls, suggestion: AccountSuggestion) -> AccountSuggestionBody:
        return cls(
            user_id=str(suggestion.user_id),
            display_name=str(suggestion.display_name),
            email_hint=suggestion.email_hint,
        )


class CuratorAssignmentBody(ResponseBody):
    id: str
    project_id: str
    user_id: str
    item_kind: str
    item_id: str | None
    assigned_by: str
    assigned_at: datetime

    @classmethod
    def of(cls, assignment: CuratorAssignment) -> CuratorAssignmentBody:
        return cls(
            id=str(assignment.id),
            project_id=str(assignment.project_id),
            user_id=str(assignment.user_id),
            item_kind=str(assignment.scope.item_kind),
            item_id=str(assignment.scope.item_id) if assignment.scope.item_id is not None else None,
            assigned_by=str(assignment.assigned_by),
            assigned_at=assignment.assigned_at,
        )
