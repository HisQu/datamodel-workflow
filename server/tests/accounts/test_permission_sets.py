"""Groups as permission sets (permissions revision 3, accepted by Johannes on 1 Nov 2026): what
a grant covers, how a project overrides an included group, and why `assess` allows or refuses.
Pure: no database. Fictional identifiers only."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest

from dmw.accounts.domain.assessment import ProjectFacts, Subject, assess
from dmw.accounts.domain.identifiers import GroupId, derived_id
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
    """R3-2's permissions table: each starter group's preset allows exactly the former role's
    actions; the release and server-key rules were never a role's. Every role saw every Run."""
    read = {
        Action.READ_PROJECT,
        Action.READ_OTHERS_RUNS,
        Action.COMMENT,
        Action.READ_REPOSITORY,
    }
    contribute = read | {Action.PROPOSE_CHANGE, Action.PUSH_REPOSITORY}
    administer = contribute | {
        Action.MANAGE_MEMBERS,
        Action.MANAGE_CURATORS,
        Action.MANAGE_PROJECT_SETTINGS,
        Action.DELETE_PROJECT,
    }
    reader, contributor, administrator = (
        ROLE_PRESETS[role]
        for role in (
            ProjectRole.READER,
            ProjectRole.CONTRIBUTOR,
            ProjectRole.PROJECT_ADMINISTRATOR,
        )
    )
    assert reader < contributor < administrator
    for grants, expected in (
        (reader, read),
        (contributor, contribute),
        (administrator, administer),
    ):
        allowed = {action for grant in grants for action in PERMISSION_ACTIONS[grant.permission]}
        assert allowed == expected


def test_without_see_others_runs_only_administrators_read_others_runs() -> None:
    """Brief of 9 Dec (run-visibility): a project switches See others' Runs off for a group, so
    its people read only their own Runs; administrators always read all. Curate alone gives
    nothing: curators see others' Runs through their group's ordinary grant (the lead's
    decision (b))."""
    viewing = Holding(READERS, grants_of(Permission.VIEW))
    seeing = Holding(READERS, grants_of(Permission.VIEW, Permission.SEE_OTHERS_RUNS))
    curating = Holding(CURATORS, frozenset({Grant(Permission.CURATE, TOOL)}))
    curators = Holding(CURATORS, curating.grants | grants_of(Permission.SEE_OTHERS_RUNS))
    others = Action.READ_OTHERS_RUNS
    assert _allowed(_subject(), others, _holding(seeing))
    assert not _allowed(_subject(), others, _holding(viewing))
    assert not _allowed(_subject(), others, _holding(viewing, curating))
    assert _allowed(_subject(), others, _holding(viewing, curators))
    assert not _allowed(_subject(), others, _holding(curators)), "a curator who may not view"
    assert _allowed(_subject(administrator=True), others, _holding())
    assert Grant(Permission.SEE_OTHERS_RUNS) in ROLE_PRESETS[ProjectRole.PROJECT_ADMINISTRATOR]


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


def test_a_derived_identifier_is_the_same_each_time_and_a_valid_uuid7() -> None:
    first = derived_id(GroupId, "a project/readers")
    assert first == derived_id(GroupId, "a project/readers")
    assert first != derived_id(GroupId, "a project/contributors")
    assert first.value.version == 7
    assert datetime.fromtimestamp((first.value.int >> 80) / 1000, tz=UTC).date().isoformat() == (
        "2026-11-01"
    )
    # Stored records carry identifiers derived since the move (7957a4150): this one is the
    # Administrators group it made, so the derivation never changes.
    assert derived_id(GroupId, "installation/administrators") == GroupId(
        UUID("01a19467-e800-754a-9b65-6b6987757a2b")
    )
