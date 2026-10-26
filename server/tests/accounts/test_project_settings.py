"""A project's rules (accounts.md PS-1, PS-2): the pure fold over the installation's
defaults, the four-eyes fact for module B, and changes with a reason against MongoDB.
Fictional people only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    PermissionChange,
    PermissionEvent,
    PermissionEventId,
    ProjectRole,
    ProjectSettingChange,
    ProjectSettingName,
)
from dmw.accounts.domain.project_settings import (
    ProjectSettings,
    executable_items_need_second_reviewer,
    parse_setting_value,
    project_settings_at,
)
from dmw.accounts.domain.values import checked_reason
from dmw.kernel.config import SecondReviewerPolicy
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.accounts.signup_support import signup_accounts
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from tests.accounts.support import ControlledClock

START = datetime(2026, 10, 26, 9, 0, tzinfo=UTC)
FOUR_EYES = ProjectSettingName.EXECUTABLE_ITEMS_REQUIRE_SECOND_REVIEWER
DEFAULTS = ProjectSettings(
    executable_items_require_second_reviewer=SecondReviewerPolicy.WHEN_SHARED
)


def _changed(project: ProjectId, policy: SecondReviewerPolicy, minutes: int) -> PermissionEvent:
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=project,
        change=PermissionChange.PROJECT_SETTING_CHANGED,
        user_id=None,
        membership=None,
        curation=None,
        setting=ProjectSettingChange(name=FOUR_EYES, value=policy, reason="Fictional reason."),
        actor=UserId.generate(),
        at=START + timedelta(minutes=minutes),
        reconstructed=False,
    )


def test_the_fold_answers_which_rule_held_at_each_time() -> None:
    project = ProjectId.generate()
    events = [
        _changed(project, SecondReviewerPolicy.ALWAYS, 10),
        _changed(project, SecondReviewerPolicy.NEVER, 20),
    ]

    def rule_at(minutes: int) -> SecondReviewerPolicy:
        settings = project_settings_at(
            project, DEFAULTS, events, START + timedelta(minutes=minutes)
        )
        return settings.executable_items_require_second_reviewer

    assert rule_at(0) is SecondReviewerPolicy.WHEN_SHARED
    assert rule_at(15) is SecondReviewerPolicy.ALWAYS
    assert rule_at(25) is SecondReviewerPolicy.NEVER
    other = project_settings_at(ProjectId.generate(), DEFAULTS, events, START + timedelta(hours=1))
    assert other == DEFAULTS


@pytest.mark.parametrize(
    ("policy", "member_count", "required"),
    [
        (SecondReviewerPolicy.ALWAYS, 1, True),
        (SecondReviewerPolicy.WHEN_SHARED, 2, True),
        (SecondReviewerPolicy.WHEN_SHARED, 1, False),
        (SecondReviewerPolicy.NEVER, 3, False),
    ],
)
def test_the_rule_and_the_member_count_decide_four_eyes(
    policy: SecondReviewerPolicy, member_count: int, *, required: bool
) -> None:
    assert executable_items_need_second_reviewer(policy, member_count=member_count) is required


def test_values_and_reasons_are_checked() -> None:
    assert parse_setting_value(FOUR_EYES, "always") is SecondReviewerPolicy.ALWAYS
    with pytest.raises(DmwError) as unknown:
        parse_setting_value(FOUR_EYES, "sometimes")
    assert unknown.value.code is ErrorCode.INVALID_VALUE
    assert checked_reason("  Two curators now.  ") == "Two curators now."
    for reason in ("   ", "x" * 501):
        with pytest.raises(DmwError):
            checked_reason(reason)


def test_the_shipped_default_is_when_shared(tmp_path: Path) -> None:
    defaults = settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    assert defaults.executable_items_require_second_reviewer is SecondReviewerPolicy.WHEN_SHARED


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_project_administrator_changes_a_rule_with_a_reason(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with signup_accounts(tmp_path, clock) as accounts:
        administrator = await set_up_administrator(accounts)
        project = await create_project(accounts, administrator, "Fictional Charters")
        rules = accounts.project_settings
        assert not await rules.executable_items_need_second_reviewer(project.id)

        cleo = await invite_and_accept(accounts, administrator, "cleo.contributor", project=project)
        assert await rules.executable_items_need_second_reviewer(project.id)

        with pytest.raises(DmwError) as denied:
            await rules.change(
                principal_of(cleo), project.id, FOUR_EYES, value="never", reason="Faster."
            )
        assert denied.value.code is ErrorCode.PERMISSION_DENIED
        with pytest.raises(DmwError) as unchanged:
            await rules.change(
                principal_of(administrator),
                project.id,
                FOUR_EYES,
                value="when_shared",
                reason="Same as before.",
            )
        assert unchanged.value.code is ErrorCode.INVALID_VALUE

        clock.advance(timedelta(minutes=1))
        states = await rules.change(
            principal_of(administrator),
            project.id,
            FOUR_EYES,
            value="never",
            reason="  We review tools in our weekly meeting.  ",
        )
        assert not await rules.executable_items_need_second_reviewer(project.id)
        [state] = states
        assert state.value is SecondReviewerPolicy.NEVER
        assert state.installation_default is SecondReviewerPolicy.WHEN_SHARED
        assert state.last_change is not None
        assert state.last_change.actor == administrator.id
        assert state.last_change.reason == "We review tools in our weekly meeting."
        # A contributor reads the rules; only changing them needs the project setting action.
        [seen] = await rules.list_settings(principal_of(cleo), project.id)
        assert seen.value is SecondReviewerPolicy.NEVER

        history = await accounts.permission_history.history(
            principal_of(administrator), project.id, limit=50
        )
        last = history[-1]
        assert last.change is PermissionChange.PROJECT_SETTING_CHANGED
        assert last.user_id is None
        assert last.setting == ProjectSettingChange(
            name=FOUR_EYES,
            value=SecondReviewerPolicy.NEVER,
            reason="We review tools in our weekly meeting.",
        )
        # Rule changes leave the roles and curations of the fold alone.
        now = await accounts.permission_history.permissions_at(
            principal_of(administrator), project.id, clock.now()
        )
        assert now.roles[cleo.id] is ProjectRole.CONTRIBUTOR
