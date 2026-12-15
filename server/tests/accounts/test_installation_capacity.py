"""The installation's two fail-safes before new accounts and projects (Johannes, 15 Dec 2026:
"if we hit 200 users or the file system is low we can have fail safes to not overflow the
server"): the account limit and the data volume's floor. Fictional people only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AccountRole,
    AccountState,
    EmailTemplate,
    InvitationTerms,
    ProjectName,
    ProjectRole,
    RegistrationClosure,
    SystemGroup,
)
from dmw.accounts.domain.installation_settings import InstallationSettings
from dmw.accounts.persistence.settings_documents import InstallationSettingsDocument
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.signup_support import last_email, register, signup_accounts, token_in
from tests.accounts.support import (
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

    from dmw.accounts import AccountsModule, GroupId, Principal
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
    # Spec: the package contract (point 2): at the limit, self-registration answers as
    # closed with a reason and an invitation that would make an account says the same;
    # existing accounts are not affected. Waiting and active accounts count; a rejected one
    # does not, so rejecting makes room.
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        admin = principal_of(administrator)
        await _set_account_limit(accounts, admin, 2)
        await register(accounts, email("bo.first"))
        status = await accounts.registration.status()
        signed_up = await _refusal(register(accounts, email("cy.second")))
        invited = await _refusal(accounts.invitations.invite(admin, _invitation("di.invited")))
        verified = await accounts.registration.confirm_verification(
            token_in(await last_email(accounts, EmailTemplate.EMAIL_VERIFICATION))
        )
        await accounts.users.reject(admin, verified.id)
        await register(accounts, email("cy.second"))

    assert status.closed_because is RegistrationClosure.ACCOUNT_LIMIT
    assert (signed_up.code, signed_up.details["limit"]) == (ErrorCode.ACCOUNT_LIMIT_REACHED, 2)
    assert invited.code is ErrorCode.ACCOUNT_LIMIT_REACHED
    assert verified.state is AccountState.PENDING_APPROVAL, "a waiting account goes on"


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_below_the_floor_nothing_new_grows_while_administrators_and_reading_go_on(
    tmp_path: Path, clock: ControlledClock
) -> None:
    # Spec: the package contract (point 2): below the data volume's floor, sign-ups, a
    # member's project and a non-administrator's invitation are refused with `storage_low`;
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
    assert [refusal.code for refusal in refusals] == [ErrorCode.STORAGE_LOW] * 3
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
