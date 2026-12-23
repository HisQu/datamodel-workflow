"""The installation's two fail-safes before new accounts and projects (accounts.md SU-1):
the account limit and the data volume's floor. Fictional people only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    EmailTemplate,
    InvitationTerms,
    ProjectName,
    ProjectRole,
    RegistrationClosure,
    SystemGroup,
)
from dmw.accounts.domain.installation_settings import InstallationSettings
from dmw.accounts.persistence.settings_documents import InstallationSettingsDocument
from dmw.kernel.data_volume import FREE_DISK_FLOOR_SETTING, DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import last_email, register, signup_accounts, token_in
from tests.accounts.support import (
    PASSWORD,
    create_project,
    email,
    invite_and_accept,
    principal_of,
    project_group,
    set_up_administrator,
)
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import Awaitable
    from pathlib import Path

    from dmw.accounts import AccountsModule, GroupId, Principal, User
    from tests.accounts.support import ControlledClock


async def _refusal(attempt: Awaitable[object]) -> DmwError:
    with pytest.raises(DmwError) as raised:
        await attempt
    return raised.value


async def _set_account_limit(accounts: AccountsModule, admin: Principal, limit: int) -> None:
    [current] = await accounts.installation_settings.history(admin, limit=1)
    await accounts.installation_settings.change(
        admin, replace(current.settings, account_limit=limit), reason="Fictional: a small server."
    )


def _invitation(local_part: str, groups: frozenset[GroupId] = frozenset()) -> InvitationTerms:
    return InvitationTerms(
        email=email(local_part),
        account_role=AccountRole.MEMBER,
        groups=groups,
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_at_the_account_limit_no_new_account_is_made_and_existing_ones_go_on(
    tmp_path: Path, clock: ControlledClock
) -> None:
    # Spec: accounts.md SU-1: accounts with a proven email count (waiting or active);
    # unconfirmed sign-ups and disabled accounts do not. At the limit a sign-up, a
    # confirmation, an invitation and accepting one sent before are refused with
    # `account_limit_reached` and no number; the link and the invitation stay usable, and
    # existing accounts go on. Disabling one or raising the limit makes room.
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        await _set_account_limit(accounts, admin, 3)
        member = await invite_and_accept(accounts, administrator, "mo.member")
        sent_before = await accounts.invitations.invite(admin, _invitation("ivo.invited"))
        await register(accounts, email("bo.first"))
        bo_link = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        await register(accounts, email("cy.second"))
        cy_link = token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        bo = await accounts.registration.confirm_verification(bo_link)
        status = await accounts.registration.status()
        refusals = [
            await _refusal(register(accounts, email("dan.third"))),
            await _refusal(accounts.registration.confirm_verification(cy_link)),
            await _refusal(
                accounts.invitations.accept(
                    sent_before.acceptance_token,
                    password=PASSWORD,
                    display_name=DisplayName("Ivo Invited"),
                )
            ),
            await _refusal(accounts.invitations.invite(admin, _invitation("eva.invited"))),
        ]
        await accounts.users.disable(admin, member.id)
        cy = await accounts.registration.confirm_verification(cy_link)
        await _set_account_limit(accounts, admin, 4)
        ivo = await accounts.invitations.accept(
            sent_before.acceptance_token, password=PASSWORD, display_name=DisplayName("Ivo Invited")
        )

    assert status.closed_because is RegistrationClosure.ACCOUNT_LIMIT
    assert [(refusal.code, refusal.details) for refusal in refusals] == [
        (ErrorCode.ACCOUNT_LIMIT_REACHED, {"setting": "account_limit"})
    ] * 4
    assert bo.state is AccountState.PENDING_APPROVAL, "a waiting account goes on"
    assert cy.state is AccountState.PENDING_APPROVAL, "the same link works once there is room"
    assert ivo.user.email == email("ivo.invited"), "the invitation too, once the limit is raised"


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_at_the_account_limit_a_seed_placeholder_is_not_claimed(
    tmp_path: Path, clock: ControlledClock
) -> None:
    # Spec: accounts.md SU-1: a seed's placeholder does not count until someone claims it,
    # so claiming one asks for the limit as any acceptance does, and so does inviting it.
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        actor = await accounts.seed_accounts.resolve(
            admin,
            email=email("historian"),
            display_name=DisplayName("Historical name"),
            source_email_verified=True,
        )
        assert actor is not None
        sent_before = await accounts.invitations.invite(admin, _invitation("historian"))
        await invite_and_accept(accounts, administrator, "mo.member")
        await _set_account_limit(accounts, admin, 2)

        async def claim() -> User:
            accepted = await accounts.invitations.accept(
                sent_before.acceptance_token,
                password=PASSWORD,
                display_name=DisplayName("The real historian"),
            )
            return accepted.user

        claimed_at_the_limit = await _refusal(claim())
        invited_at_the_limit = await _refusal(
            accounts.invitations.invite(admin, _invitation("historian"))
        )
        await _set_account_limit(accounts, admin, 3)
        claimed = await claim()

    assert claimed_at_the_limit.code is ErrorCode.ACCOUNT_LIMIT_REACHED
    assert invited_at_the_limit.code is ErrorCode.ACCOUNT_LIMIT_REACHED
    assert (claimed.id, claimed.state) == (actor.id, AccountState.ACTIVE)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_below_the_floor_nothing_new_grows_while_administrators_and_reading_go_on(
    tmp_path: Path, clock: ControlledClock
) -> None:
    # Spec: accounts.md SU-1: below the data volume's floor, sign-ups, a member's project
    # and a non-administrator's invitation are refused with `storage_low` and no number;
    # an administrator's project and invitation, and reading, go on. The administrator sees
    # both fail-safes; nobody else does.
    full = DataVolume(tmp_path, 1 << 62)
    async with signup_accounts(tmp_path, clock, data_volume=full) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        project = await create_project(accounts, administrator, "Fictional charters")
        lead = await invite_and_accept(
            accounts,
            administrator,
            "lea.lead",
            project=project,
            role=ProjectRole.PROJECT_ADMINISTRATOR,
        )
        readers = await project_group(accounts, lead, project.id, SystemGroup.READERS)
        status = await accounts.registration.status()
        refusals = [
            await _refusal(register(accounts, email("bo.new"))),
            await _refusal(
                accounts.projects.create(principal_of(lead), ProjectName("Fictional letters"))
            ),
            await _refusal(
                accounts.invitations.invite(
                    principal_of(lead), _invitation("cy.guest", frozenset({readers}))
                )
            ),
        ]
        read = await accounts.projects.get(principal_of(lead), project.id)
        capacity = await accounts.installation_settings.capacity(admin)
        hidden = await _refusal(accounts.installation_settings.capacity(principal_of(lead)))

    assert status.closed_because is RegistrationClosure.STORAGE_LOW
    assert [(refusal.code, refusal.details) for refusal in refusals] == [
        (ErrorCode.STORAGE_LOW, {"setting": FREE_DISK_FLOOR_SETTING})
    ] * 3
    assert read.project.id == project.id
    assert (capacity.accounts, capacity.account_limit, capacity.volume.low) == (2, 200, True)
    assert hidden.code is ErrorCode.PERMISSION_DENIED


def test_a_settings_record_without_the_limit_reads_as_200_and_keeps_the_default_unwritten(
    tmp_path: Path,
) -> None:
    # Spec: the package contract (stored data): an optional field, absent = the default, no
    # migration; a record holding the default stays readable by an older server.
    first_start = InstallationSettings.from_configuration(
        settings_with_local_configuration(tmp_path, "").accounts
    )
    written = InstallationSettingsDocument.of(first_start).to_document()
    unlimited = InstallationSettingsDocument.of(replace(first_start, account_limit=None))

    assert "account_limit" not in written
    assert InstallationSettingsDocument.from_document(written).domain().account_limit == 200
    assert unlimited.to_document()["account_limit"] is None
