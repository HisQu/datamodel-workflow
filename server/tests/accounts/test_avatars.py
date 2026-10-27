"""People's pictures (F14): one per account, set and removed by its owner. Fictional data."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.accounts.support import invite_and_accept, principal_of, set_up_administrator

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x02" * 64


async def test_a_new_picture_replaces_the_old_and_others_see_it(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "bo.member")
    assert await accounts.avatars.picture_of(member.id) is None

    first = await accounts.avatars.replace(principal_of(member), PNG)
    second = await accounts.avatars.replace(principal_of(member), JPEG)
    assert second.version != first.version

    seen = await accounts.avatars.picture_of(member.id)
    assert seen is not None
    assert (seen.content, seen.version) == (JPEG, second.version)
    assert await accounts.avatars.picture_of(administrator.id) is None


async def test_removing_a_picture_leaves_none_and_may_repeat(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    await accounts.avatars.replace(principal_of(administrator), PNG)
    await accounts.avatars.remove(principal_of(administrator))
    await accounts.avatars.remove(principal_of(administrator))
    assert await accounts.avatars.picture_of(administrator.id) is None
