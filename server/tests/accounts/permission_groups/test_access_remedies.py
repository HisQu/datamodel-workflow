"""What a refusal says would open it (GS-8; Johannes, 1 Nov: "one unified way … turned on/off
as a feature by just switching a single boolean"): the groups that give the missing grant, and
the people who may put the person into one, by the same checks as adding a member (GS-3, GS-4).
Named only to someone who may read the project (R3-5). Pure: no database. Fictional names."""

from __future__ import annotations

from dmw.accounts.domain.access_remedies import (
    Person,
    giving_groups,
    lacks,
    offered_groups,
    remedy,
)
from dmw.accounts.domain.assessment import ProjectFacts
from dmw.accounts.domain.permission_sets import Grant, Permission, SystemGroup
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.kernel.ids import ProjectId, UserId
from tests.accounts.permission_groups.state_builder import ScopeBuilder

PROPOSE = Grant(Permission.PROPOSE)
VIEW = Grant(Permission.VIEW)


class _Project:
    """A project: its Administrators (Ada), Leads who manage people but don't propose (Lea),
    Proposers, Contributors who also release, and Readers (Rob); and an installation
    administrator (Ina) in no group of it. The list's order is that one."""

    def __init__(self) -> None:
        self.id = ProjectId.generate()
        self.ada, self.lea, self.rob, self.ina, self.out = (UserId.generate() for _ in range(5))
        scope = ScopeBuilder()
        self.administrators = scope.group(
            "Administrators",
            Permission.VIEW,
            Permission.PROPOSE,
            Permission.MANAGE_PEOPLE,
            project=self.id,
            system=SystemGroup.PROJECT_ADMINISTRATORS,
            people=(self.ada,),
        )
        self.leads = scope.group(
            "Leads", Permission.VIEW, Permission.MANAGE_PEOPLE, project=self.id, people=(self.lea,)
        )
        self.proposers = scope.group(
            "Proposers", Permission.VIEW, Permission.PROPOSE, project=self.id
        )
        self.contributors = scope.group(
            "Contributors", Permission.VIEW, Permission.PROPOSE, Permission.RELEASE, project=self.id
        )
        self.readers = scope.group("Readers", Permission.VIEW, project=self.id, people=(self.rob,))
        scope.order(
            self.id,
            self.administrators,
            self.leads,
            self.contributors,
            self.proposers,
            self.readers,
        )
        self.state = scope.state
        self.facts = ProjectFacts(
            project_id=self.id, state=ProjectState.ACTIVE, installation_owned=False
        )

    def people(self) -> list[Person]:
        return [
            Person(user_id=self.ada, administrator=False),
            Person(user_id=self.lea, administrator=False),
            Person(user_id=self.rob, administrator=False),
            Person(user_id=self.ina, administrator=True),
        ]


def test_a_refusal_names_the_groups_that_give_it_and_the_projects_own_deciders() -> None:
    """Rob reads the project but may not propose: the groups that would let him are named, the
    project's Administrators among them, and Ada decides; Lea manages people but may not give a
    permission she lacks (GS-4), and the installation's administrator is not named while the
    project has its own decider."""
    project = _Project()

    found = remedy(
        project.state,
        PROPOSE,
        project=project.facts,
        requester=project.rob,
        deciders=project.people(),
        named=True,
        requests_on=True,
    )

    assert found.holders == (project.administrators, project.contributors, project.proposers)
    assert found.deciders == (project.ada,)
    assert found.can_request


def test_someone_who_may_not_read_the_project_is_told_only_what_is_missing() -> None:
    project = _Project()

    found = remedy(
        project.state,
        VIEW,
        project=project.facts,
        requester=project.out,
        deciders=project.people(),
        named=False,
        requests_on=True,
    )

    assert found.grant == VIEW
    assert found.holders == ()
    assert found.deciders == ()
    assert found.can_request, "they may still ask; whoever decides sees the request"


def test_with_requests_switched_off_the_refusal_still_says_what_and_who() -> None:
    project = _Project()

    found = remedy(
        project.state,
        PROPOSE,
        project=project.facts,
        requester=project.rob,
        deciders=project.people(),
        named=True,
        requests_on=False,
    )

    assert not found.can_request
    assert found.deciders == (project.ada,)


def test_the_installations_administrators_decide_where_the_project_has_nobody_who_may() -> None:
    project = _Project()
    without_ada = [person for person in project.people() if person.user_id != project.ada]

    found = remedy(
        project.state,
        PROPOSE,
        project=project.facts,
        requester=project.rob,
        deciders=without_ada,
        named=True,
        requests_on=True,
    )

    assert found.deciders == (project.ina,)


def test_nobody_who_may_grant_it_means_nothing_to_ask() -> None:
    project = _Project()
    managers_only = [Person(user_id=project.lea, administrator=False)]

    found = remedy(
        project.state,
        PROPOSE,
        project=project.facts,
        requester=project.rob,
        deciders=managers_only,
        named=True,
        requests_on=True,
    )

    assert found.deciders == ()
    assert not found.can_request


def test_offers_put_the_group_that_adds_least_first() -> None:
    """Least privilege: Proposers adds only Propose. Contributors (Release too) and the project's
    Administrators (Manage people too) add as much, and the list ranks groups, so the lower one,
    Contributors, comes before Administrators."""
    project = _Project()
    holders = giving_groups(project.state, PROPOSE, project.id)

    offers = offered_groups(
        project.state,
        holders,
        project=project.facts,
        requester=project.rob,
        decider=Person(user_id=project.ina, administrator=True),
    )

    assert [offer.group_id for offer in offers] == [
        project.proposers,
        project.contributors,
        project.administrators,
    ]
    assert {scoped.grant for scoped in offers[0].adds} == {PROPOSE}


def test_what_one_may_ask_for_is_what_the_permission_check_refuses_for_lack_of_it() -> None:
    """Sol R1 S1: an installation's administrator manages every project, yet the check refuses
    them Propose where no group gives it, so they may ask for it; they lack no installation
    permission. In no group of the project, they are refused for View first, as the
    refusal says. Rob, a reader, lacks Propose; Ada holds it."""
    project = _Project()
    reading_administrator = Person(user_id=project.rob, administrator=True)
    ina = Person(user_id=project.ina, administrator=True)

    assert lacks(project.state, reading_administrator, PROPOSE, project.facts)
    assert not lacks(project.state, ina, Grant(Permission.MANAGE_ACCOUNTS), None)
    assert lacks(project.state, ina, VIEW, project.facts)
    assert not lacks(project.state, ina, PROPOSE, project.facts), "View comes first"
    assert lacks(
        project.state, Person(user_id=project.rob, administrator=False), PROPOSE, project.facts
    )
    assert not lacks(
        project.state, Person(user_id=project.ada, administrator=False), PROPOSE, project.facts
    )
