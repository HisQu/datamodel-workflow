"""Account suggestions for putting people into a group (F15): who sees them, and what they
reveal. Suggestions are per group; that its own members are left out is
tests/accounts/permission_groups' to say."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import ClientAddress, SystemGroup
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    open_test_accounts,
    principal_of,
    project_group,
    set_up_administrator,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ADDRESS = ClientAddress("192.0.2.7")
TWO_PER_ACCOUNT = (
    "member_suggestions = "
    "{ window_minutes = 1, requests_per_account = 2, requests_per_client_address = 100 }"
)


async def test_suggestions_match_a_name_word_or_a_whole_email_and_mask_the_address(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        project = await create_project(accounts, administrator, "Fictional charters")
        lea = await invite_and_accept(accounts, administrator, "lea.reader")
        await invite_and_accept(accounts, administrator, "max.member", project=project)
        disabled = await invite_and_accept(accounts, administrator, "lea.gone")
        await accounts.users.disable(principal_of(administrator), disabled.id)
        acting = principal_of(administrator)
        readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)

        async def suggested(typed: str) -> list[tuple[str, str]]:
            suggestions = await accounts.group_members.suggest(acting, readers, typed, ADDRESS)
            return [(str(entry.display_name), entry.email_hint) for entry in suggestions]

        assert await suggested("rea") == [("Lea Reader", "l…@example.org")]
        assert await suggested("  LEA  ") == [("Lea Reader", "l…@example.org")], (
            "case and spacing do not matter; a disabled account is never suggested"
        )
        assert await suggested("lea.reader@example.org") == [("Lea Reader", "l…@example.org")]
        assert await suggested("lea.reader@") == [], "part of an address matches nothing"
        assert await suggested("ead") == [], "a name matches from the start of a word"
        assert await suggested("max") == [("Max Member", "m…@example.org")], (
            "someone in another of the project's groups may be put into this one"
        )
        assert await suggested("le") == [], "too short to suggest anyone"

        (suggestion,) = await accounts.group_members.suggest(acting, readers, "rea", ADDRESS)
        await accounts.group_members.add_member(acting, readers, suggestion.user_id)
        view = await accounts.access_lists.project_list(acting, project.id)
        (listed,) = (group for group in view.access.groups if group.group.id == readers)
        assert listed.members == frozenset({lea.id})


async def test_only_who_may_manage_people_is_suggested_anyone(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with open_test_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        project = await create_project(accounts, administrator, "Fictional ledgers")
        contributor = await invite_and_accept(
            accounts, administrator, "cleo.contrib", project=project
        )
        outsider = await invite_and_accept(accounts, administrator, "ned.outsider")
        readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)

        for asking in (contributor, outsider):
            with pytest.raises(DmwError) as raised:
                await accounts.group_members.suggest(principal_of(asking), readers, "ada", ADDRESS)
            assert raised.value.code is ErrorCode.PERMISSION_DENIED


async def test_suggestions_are_limited_per_account(tmp_path: Path, clock: ControlledClock) -> None:
    async with open_test_accounts(tmp_path, clock, extra_configuration=TWO_PER_ACCOUNT) as accounts:
        administrator = await set_up_administrator(accounts)
        project = await create_project(accounts, administrator, "Fictional rolls")
        acting = principal_of(administrator)
        readers = await project_group(accounts, administrator, project.id, SystemGroup.READERS)
        for typed in ("abc", "abcd"):
            await accounts.group_members.suggest(acting, readers, typed, ADDRESS)

        with pytest.raises(DmwError) as raised:
            await accounts.group_members.suggest(acting, readers, "abcde", ADDRESS)

        assert raised.value.code is ErrorCode.RATE_LIMITED
