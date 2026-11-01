"""Groups as permission sets (permissions revision 3, accepted by Johannes on 1 Nov 2026): what
a grant covers, how a project overrides an included group, and why `assess` allows or refuses.
Pure: no database. Fictional identifiers only."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from dmw.accounts.domain.assessment import ProjectFacts, Subject, assess
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.legacy_permissions import PROJECT_ROLE_ACTIONS
from dmw.accounts.domain.permission_mapping import derived_id, upward_closed
from dmw.accounts.domain.permission_sets import (
    PERMISSION_ACTIONS,
    ROLE_PRESETS,
    Grant,
    Override,
    Permission,
    granted_here,
    grants_of,
)
from dmw.accounts.domain.permission_state import Holding, ProjectHoldings
from dmw.accounts.domain.permissions import (
    Action,
    ItemResource,
    ProjectResource,
)
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.accounts.domain.projects import CurationScope, ProjectRole
from dmw.accounts.domain.values import ItemKindName
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId

TOOL = ItemKindName("tool")
STEP = ItemKindName("step")
PROJECT = ProjectId.generate()
READERS = GroupId.generate()
CURATORS = GroupId.generate()


def _subject(*, administrator: bool = False, installation: bool = False) -> Subject:
    return Subject(
        user_id=UserId.generate(), administrator=administrator, installation=installation
    )


def _facts(
    *, state: ProjectState = ProjectState.ACTIVE, installation_owned: bool = False
) -> ProjectFacts:
    return ProjectFacts(project_id=PROJECT, state=state, installation_owned=installation_owned)


def _holding(*holdings: Holding, items: frozenset[CurationScope] = frozenset()) -> ProjectHoldings:
    return ProjectHoldings(holdings=holdings, item_curations=items)


def _allowed(
    subject: Subject, action: Action, holdings: ProjectHoldings, facts: ProjectFacts | None = None
) -> bool:
    resource = ProjectResource(PROJECT)
    return assess(
        subject,
        action,
        resource,
        project=facts or _facts(),
        project_holdings=holdings,
        installation_holdings=(),
    ).allowed


def test_every_action_but_reporting_a_problem_needs_exactly_one_permission() -> None:
    covered = [action for actions in PERMISSION_ACTIONS.values() for action in actions]
    assert sorted(covered) == sorted(set(covered))
    assert set(covered) == set(Action) - {Action.REPORT_PROBLEM}


def test_the_former_roles_nest_and_allow_what_they_allowed() -> None:
    reader, contributor, administrator = (
        ROLE_PRESETS[role]
        for role in (
            ProjectRole.READER,
            ProjectRole.CONTRIBUTOR,
            ProjectRole.PROJECT_ADMINISTRATOR,
        )
    )
    assert reader < contributor < administrator
    for role, grants in ROLE_PRESETS.items():
        allowed = {action for grant in grants for action in PERMISSION_ACTIONS[grant.permission]}
        assert allowed == PROJECT_ROLE_ACTIONS[role]


def test_a_project_switches_an_included_groups_grants_on_or_off_there_only() -> None:
    base = grants_of(Permission.VIEW, Permission.PROPOSE)
    release = Grant(Permission.RELEASE)
    propose = Grant(Permission.PROPOSE)
    assert granted_here(base, {}) == base
    assert granted_here(base, {propose: Override.OFF}) == grants_of(Permission.VIEW)
    assert granted_here(base, {release: Override.ON}) == base | {release}
    # Off changes only that group's part: another group still gives what it gives.
    narrowed = Holding(READERS, granted_here(base, {propose: Override.OFF}))
    other = Holding(CURATORS, base)
    assert _allowed(_subject(), Action.PROPOSE_CHANGE, _holding(narrowed, other))
    assert not _allowed(_subject(), Action.PROPOSE_CHANGE, _holding(narrowed))


def test_curate_names_one_kind_and_reads_back_as_written() -> None:
    grant = Grant(Permission.CURATE, TOOL)
    assert Grant.parse(str(grant)) == grant
    assert Grant.parse("view") == Grant(Permission.VIEW)
    with pytest.raises(DmwError):
        Grant(Permission.CURATE)
    with pytest.raises(DmwError):
        Grant(Permission.VIEW, TOOL)


def test_a_project_grant_counts_only_for_someone_who_may_view_the_project() -> None:
    curating = Holding(CURATORS, frozenset({Grant(Permission.CURATE, TOOL)}))
    keys = Holding(CURATORS, grants_of(Permission.SERVER_KEYS))
    tool = ItemResource(project_id=PROJECT, item_kind=TOOL, item_id=ItemId.generate())

    def review(holdings: ProjectHoldings) -> bool:
        return assess(
            _subject(),
            Action.REVIEW_CHANGE,
            tool,
            project=_facts(),
            project_holdings=holdings,
            installation_holdings=(),
        ).allowed

    assert not review(_holding(curating))
    assert review(_holding(curating, Holding(READERS, grants_of(Permission.VIEW))))
    assert not _allowed(_subject(), Action.USE_SERVER_KEYS, _holding(keys))
    refused = assess(
        _subject(),
        Action.REVIEW_CHANGE,
        tool,
        project=_facts(),
        project_holdings=_holding(curating),
        installation_holdings=(),
    )
    assert refused.refusal is not None
    assert refused.refusal.missing == Grant(Permission.VIEW)


@pytest.mark.parametrize(
    ("roles", "closed"),
    [
        (frozenset(), True),
        (frozenset({ProjectRole.PROJECT_ADMINISTRATOR}), True),
        (frozenset({ProjectRole.CONTRIBUTOR, ProjectRole.PROJECT_ADMINISTRATOR}), True),
        (frozenset(ProjectRole), True),
        (frozenset({ProjectRole.READER}), False),
        (frozenset({ProjectRole.CONTRIBUTOR}), False),
        (frozenset({ProjectRole.READER, ProjectRole.PROJECT_ADMINISTRATOR}), False),
    ],
)
def test_release_roles_map_by_role_only_when_closed_upwards(
    roles: frozenset[ProjectRole], *, closed: bool
) -> None:
    assert upward_closed(roles) is closed


def test_a_derived_identifier_is_the_same_each_time_and_a_valid_uuid7() -> None:
    first = derived_id(GroupId, "a project/readers")
    assert first == derived_id(GroupId, "a project/readers")
    assert first != derived_id(GroupId, "a project/contributors")
    assert first.value.version == 7
    assert datetime.fromtimestamp((first.value.int >> 80) / 1000, tz=UTC).date().isoformat() == (
        "2026-11-01"
    )
