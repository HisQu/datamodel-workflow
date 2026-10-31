"""Request bodies of the accounts routes, and their translation into domain values.

Bodies carry plain strings; the domain values validate them and answer with
`invalid_value` or `invalid_identifier`. Secrets are `SecretStr`, so they never appear
in a `repr`, a log line or a validation error.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from dmw.accounts import (
    AccountRole,
    CurationScope,
    DisplayName,
    EmailAddress,
    GroupId,
    InvitationTerms,
    InvitedMembership,
    ItemKindName,
    Password,
    PasswordCredentials,
    ProjectName,
    ProjectRole,
    SecretToken,
    SessionTransport,
)
from dmw.kernel.ids import ItemId, ProjectId


class RequestBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FirstAdministratorSetupBody(RequestBody):
    setup_token: SecretStr
    email: str
    password: SecretStr
    display_name: str


class LoginBody(RequestBody):
    email: str
    password: SecretStr
    transport: SessionTransport

    def credentials(self) -> PasswordCredentials:
        return PasswordCredentials(
            email=EmailAddress.parse(self.email),
            password=Password(self.password.get_secret_value()),
        )


class InvitedMembershipBody(RequestBody):
    project_id: str
    role: ProjectRole


class InvitationBody(RequestBody):
    email: str
    account_role: AccountRole
    membership: InvitedMembershipBody | None
    groups: list[str] = Field(
        default_factory=list,
        description="The groups the person joins once active: installation groups from an "
        "administrator, or the invited project's own groups (F133).",
    )

    def terms(self) -> InvitationTerms:
        return InvitationTerms(
            email=EmailAddress.parse(self.email),
            account_role=self.account_role,
            membership=(
                InvitedMembership(ProjectId.parse(self.membership.project_id), self.membership.role)
                if self.membership is not None
                else None
            ),
            groups=frozenset(GroupId.parse(group) for group in self.groups),
        )


class InvitationAcceptanceBody(RequestBody):
    acceptance_token: SecretStr
    password: SecretStr
    display_name: str


class InvitationPreviewBody(RequestBody):
    """In a body, not the URL, so the token stays out of logs and history."""

    acceptance_token: SecretStr


class ProjectCreationBody(RequestBody):
    name: str
    start_with_dmw_library: bool = Field(
        default=True,
        description="Whether the project starts pinning the DMW library, with its starters "
        "(ADR-0037 D2). A seed that brings its own bindings, which pin the DMW library, says "
        "false and starts the project once they are loaded (`POST /projects/{id}/start`).",
    )

    def project_name(self) -> ProjectName:
        return ProjectName.parse(self.name)


class MemberAdditionBody(RequestBody):
    """An account found through the member suggestions."""

    user_id: str
    role: ProjectRole


class MemberSuggestionQueryBody(RequestBody):
    """What was typed in the add-member field. In a body, not the URL, so names and
    addresses being typed stay out of access logs."""

    query: str


class MemberRoleBody(RequestBody):
    role: ProjectRole


class CuratorAssignmentBody(RequestBody):
    user_id: str
    item_kind: str
    item_id: str | None
    """None: the user curates every item of the kind in the project."""

    def scope(self) -> CurationScope:
        return CurationScope(
            item_kind=ItemKindName(self.item_kind),
            item_id=ItemId.parse(self.item_id) if self.item_id is not None else None,
        )


def password_of(secret: SecretStr) -> Password:
    return Password(secret.get_secret_value())


def token_of(secret: SecretStr) -> SecretToken:
    return SecretToken(secret.get_secret_value())


def display_name_of(text: str) -> DisplayName:
    return DisplayName.parse(text)
