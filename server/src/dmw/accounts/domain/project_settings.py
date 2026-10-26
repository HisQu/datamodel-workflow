"""A project's rules (accounts.md PS-1): typed settings that start at the installation's
defaults and change only through recorded events, each with a reason.

The value in force is the fold of the project's `project_setting_changed` events over the
defaults, so the permission history answers what held at any time. Built provisionally,
awaiting acceptance: the first rule decides who may merge (ADR-0028 is proposed).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from dmw.kernel.config import SecondReviewerPolicy
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.kernel.config import ProjectDefaultSettings
    from dmw.kernel.ids import ProjectId

MAXIMUM_REASON_CHARACTERS: Final = 500


class ProjectSettingName(StrEnum):
    """Each rule a project can set. D24's "who may merge which kind of change" adds its
    rows here (ADR-0028)."""

    EXECUTABLE_ITEMS_REQUIRE_SECOND_REVIEWER = "executable_items_require_second_reviewer"
    """Four eyes on tools and skills with code (reviews.md R-2, PS-2)."""


ProjectSettingValue = SecondReviewerPolicy
"""Every rule's value type; a union once a rule of another type exists."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettings:
    """The rules of one project at one time."""

    executable_items_require_second_reviewer: SecondReviewerPolicy

    @classmethod
    def from_defaults(cls, defaults: ProjectDefaultSettings) -> Self:
        return cls(
            executable_items_require_second_reviewer=(
                defaults.executable_items_require_second_reviewer
            )
        )

    def value_of(self, name: ProjectSettingName) -> ProjectSettingValue:
        match name:
            case ProjectSettingName.EXECUTABLE_ITEMS_REQUIRE_SECOND_REVIEWER:
                return self.executable_items_require_second_reviewer

    def with_value(self, name: ProjectSettingName, value: ProjectSettingValue) -> Self:
        match name:
            case ProjectSettingName.EXECUTABLE_ITEMS_REQUIRE_SECOND_REVIEWER:
                return replace(self, executable_items_require_second_reviewer=value)


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettingChange:
    """What a `project_setting_changed` event says: one rule's new value, and why."""

    name: ProjectSettingName
    value: ProjectSettingValue
    reason: str


def parse_setting_value(name: ProjectSettingName, raw: str) -> ProjectSettingValue:
    """The typed value of `raw` for the rule `name`; `invalid_value` if it has none."""
    match name:
        case ProjectSettingName.EXECUTABLE_ITEMS_REQUIRE_SECOND_REVIEWER:
            allowed = [policy.value for policy in SecondReviewerPolicy]
            if raw not in allowed:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    f"The rule {name.value} takes one of: {', '.join(allowed)}.",
                    details={"field": "value", "allowed": ", ".join(allowed)},
                )
            return SecondReviewerPolicy(raw)


def checked_reason(reason: str) -> str:
    """The reason, trimmed; `invalid_value` when empty or too long (PS-1)."""
    trimmed = reason.strip()
    if not trimmed or len(trimmed) > MAXIMUM_REASON_CHARACTERS:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"A rule change needs a reason of 1 to {MAXIMUM_REASON_CHARACTERS} characters.",
            details={"field": "reason", "maximum": MAXIMUM_REASON_CHARACTERS},
        )
    return trimmed


def project_settings_at(
    project_id: ProjectId,
    defaults: ProjectSettings,
    events: Iterable[PermissionEvent],
    at: datetime,
) -> ProjectSettings:
    """Replay the project's setting changes up to and including `at` over the defaults."""
    settings = defaults
    for event in sorted(events, key=lambda event: event.id.value):
        if event.project_id != project_id or event.at > at or event.setting is None:
            continue
        settings = settings.with_value(event.setting.name, event.setting.value)
    return settings


def executable_items_need_second_reviewer(
    policy: SecondReviewerPolicy, *, member_count: int
) -> bool:
    """Whether a change set's authors' own coverage of executable items does not count
    (reviews.md R-2): always, never, or once the project has more than one member."""
    return policy is SecondReviewerPolicy.ALWAYS or (
        policy is SecondReviewerPolicy.WHEN_SHARED and member_count > 1
    )
