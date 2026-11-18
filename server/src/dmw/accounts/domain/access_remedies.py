"""What would open an action someone is refused (GS-8; Johannes, 1 Nov: "one unified way …
turned on/off as a feature by just switching a single boolean"): the grant they lack, the
groups that give it, and the people who may put them into one of those groups.

Whoever may put someone into a group passes the same three checks as adding a member: the
scope's manage permission, the group's rank and the grant authority (GS-3, GS-4). A request
goes to them, and granting it puts the person into the group they choose. Nothing here reads a
database or a clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.accounts.domain.assessment import Block, Subject, assess
from dmw.accounts.domain.group_management import (
    may_give,
    may_manage_group,
    newly_given,
    scope_list,
)
from dmw.accounts.domain.permission_sets import PERMISSION_ACTIONS, SystemGroup
from dmw.accounts.domain.permissions import (
    ACTION_RESOURCE_KINDS,
    Action,
    InstallationResource,
    ItemResource,
    ProjectResource,
    ResourceKind,
)
from dmw.kernel.action_decisions import ActionDecision, PermissionRefusal
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.assessment import AccessDecision, ProjectFacts
    from dmw.accounts.domain.group_management import ScopedGrant
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import Grant
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Resource
    from dmw.kernel.action_decisions import AccessRemedy
    from dmw.kernel.ids import ProjectId, UserId


_NEVER_OFFERED = frozenset({SystemGroup.ADMINISTRATORS, SystemGroup.EVERYONE})
"""Everyone has no members to add, and Administrators give everything at once: a request asks
for one permission, so it never offers the installation's administrator rights."""


class AccessAction(ActionDecision[Action, PermissionRefusal | Block]):
    """One of module A's actions and whether the person may take it now (SOT-02): refused by
    a block, or for a missing permission with what would open it."""


def served(decision: AccessDecision, remedy: AccessRemedy | None) -> AccessAction:
    """`assess`'s answer in the shape every module serves."""
    refusal = decision.refusal
    return AccessAction(
        action=decision.action, refusal=None if refusal is None else refusal.code, remedy=remedy
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Person:
    """An active account: one refused, or one who might grant what they lack."""

    user_id: UserId
    administrator: bool
    """In the installation's Administrators."""


def lacks(
    state: PermissionState, person: Person, grant: Grant, project: ProjectFacts | None
) -> bool:
    """Whether `assess` refuses them some action for lack of exactly this grant, in the project
    or at the installation: what a request may ask for. An installation's administrator lacks
    no installation permission, yet may lack Propose or Curate in a project."""
    subject = Subject(
        user_id=person.user_id, administrator=person.administrator, installation=False
    )
    installation = state.installation_holdings(person.user_id)
    for action in PERMISSION_ACTIONS.get(grant.permission, frozenset()):
        kind = ACTION_RESOURCE_KINDS[action]
        resource: Resource
        if kind is ResourceKind.INSTALLATION:
            resource = InstallationResource()
        elif project is None:
            continue
        elif kind is ResourceKind.PROJECT:
            resource = ProjectResource(project.project_id)
        elif grant.kind is not None:
            # Any item of the kind: one item's own curators don't make the kind's.
            resource = ItemResource(project.project_id, grant.kind, ItemId.generate())
        else:
            continue
        in_project = project if kind is not ResourceKind.INSTALLATION else None
        decision = assess(
            subject,
            action,
            resource,
            project=in_project,
            project_holdings=None
            if in_project is None
            else state.project_holdings(person.user_id, in_project.project_id),
            installation_holdings=installation,
        )
        if decision.refusal is not None and decision.refusal.missing == grant:
            return True
    return False


def reads_project(state: PermissionState, person: Person, project: ProjectFacts) -> bool:
    """Whether they may read the project, as `assess` answers it over the whole state."""
    return assess(
        Subject(user_id=person.user_id, administrator=person.administrator, installation=False),
        Action.READ_PROJECT,
        ProjectResource(project.project_id),
        project=project,
        project_holdings=state.project_holdings(person.user_id, project.project_id),
        installation_holdings=state.installation_holdings(person.user_id),
    ).allowed


@dataclass(frozen=True, slots=True, kw_only=True)
class Remedy:
    """What would open the refused action. Who decides is named only to someone who may read
    the project already (R3-5); an installation permission names nobody."""

    grant: Grant
    holders: tuple[GroupId, ...]
    """The groups that give it, first on top; empty where nobody is named."""
    deciders: tuple[UserId, ...]
    """Who may grant it, the project's own people before the installation's administrators;
    empty where nobody is named."""
    can_request: bool
    """Requests are switched on and someone could grant this one."""


def remedy(  # noqa: PLR0913 - the refusal and what it is answered over
    state: PermissionState,
    grant: Grant,
    *,
    project: ProjectFacts | None,
    requester: UserId,
    deciders: Iterable[Person],
    named: bool,
    requests_on: bool,
) -> Remedy:
    """The remedy of a refusal for lack of `grant`, in `project` or the installation. `named`:
    the requester may read the project, so its groups and people may be named to them."""
    holders = giving_groups(state, grant, None if project is None else project.project_id)
    granting = tuple(
        decider
        for decider in deciders
        if decider.user_id != requester
        and offered_groups(state, holders, project=project, requester=requester, decider=decider)
    )
    shown = named and project is not None
    own = tuple(decider.user_id for decider in granting if not decider.administrator)
    return Remedy(
        grant=grant,
        holders=holders if shown else (),
        deciders=(own or tuple(decider.user_id for decider in granting)) if shown else (),
        can_request=requests_on and bool(granting),
    )


def givers(
    state: PermissionState,
    *,
    project: ProjectFacts,
    deciders: Iterable[Person],
    viewer: UserId,
    newcomer: UserId,
) -> tuple[UserId, ...]:
    """Who, besides `viewer`, may put a newcomer (`newcomer`, an account in no group) into one of
    the project's groups, as adding a person checks it: its people first, else the installation's
    administrators, as `remedy` names deciders (walk 6, 17 Nov)."""
    groups = giving_groups_of(state, project.project_id)
    granting = tuple(
        decider
        for decider in deciders
        if decider.user_id != viewer
        and offered_groups(state, groups, project=project, requester=newcomer, decider=decider)
    )
    own = tuple(decider.user_id for decider in granting if not decider.administrator)
    return own or tuple(decider.user_id for decider in granting)


def giving_groups_of(state: PermissionState, project_id: ProjectId | None) -> tuple[GroupId, ...]:
    """The groups of the scope's list a request may offer: not Administrators or Everyone."""
    return tuple(
        group_id
        for group_id in scope_list(state, project_id)
        if _system(state, group_id) not in _NEVER_OFFERED
    )


def giving_groups(
    state: PermissionState, grant: Grant, project_id: ProjectId | None
) -> tuple[GroupId, ...]:
    """The groups of the scope's list that give `grant` there, first on top, that a request
    may offer."""
    return tuple(
        group_id
        for group_id in giving_groups_of(state, project_id)
        if grant in _gives(state, group_id, project_id)
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Offer:
    """A group a decider may put the requester into, and everything joining it gives them."""

    group_id: GroupId
    adds: frozenset[ScopedGrant]


def offered_groups(
    state: PermissionState,
    holders: Iterable[GroupId],
    *,
    project: ProjectFacts | None,
    requester: UserId,
    decider: Person,
) -> tuple[Offer, ...]:
    """The groups among `holders` the decider may put the requester into, the one that adds
    least first (least privilege); of two that add as much, the one lower in the list, which
    ranks groups."""
    offers: list[tuple[int, Offer]] = []
    for index, group_id in enumerate(holders):
        if requester in state.members.get(group_id, frozenset()):
            continue
        if not _may_put_into(state, group_id, project=project, decider=decider):
            continue
        added = newly_given(state, state.with_member(group_id, requester), (requester,))
        if all(
            may_give(
                state,
                scoped,
                actor=decider.user_id,
                administrator=decider.administrator,
                joining=True,
            )
            for scoped in added
        ):
            offers.append((index, Offer(group_id=group_id, adds=added)))
    ranked = sorted(offers, key=lambda offer: (len(offer[1].adds), -offer[0]))
    return tuple(offer for _, offer in ranked)


def _may_put_into(
    state: PermissionState, group_id: GroupId, *, project: ProjectFacts | None, decider: Person
) -> bool:
    """The scope's manage permission and the group's rank, as adding a member checks them."""
    group = state.groups[group_id]
    subject = Subject(
        user_id=decider.user_id, administrator=decider.administrator, installation=False
    )
    installation = state.installation_holdings(decider.user_id)
    if group.project_id is None:
        decision = assess(
            subject,
            Action.MANAGE_ACCOUNTS,
            InstallationResource(),
            project=None,
            project_holdings=None,
            installation_holdings=installation,
        )
    elif project is not None and project.project_id == group.project_id:
        decision = assess(
            subject,
            Action.MANAGE_MEMBERS,
            ProjectResource(group.project_id),
            project=project,
            project_holdings=state.project_holdings(decider.user_id, group.project_id),
            installation_holdings=installation,
        )
    else:
        return False
    return decision.allowed and may_manage_group(
        state,
        group_id,
        project_id=group.project_id,
        actor=decider.user_id,
        administrator=decider.administrator,
    )


def _gives(
    state: PermissionState, group_id: GroupId, project_id: ProjectId | None
) -> frozenset[Grant]:
    if project_id is not None:
        return state.grants_in(group_id, project_id)
    return state.own_grants(group_id)


def _system(state: PermissionState, group_id: GroupId) -> SystemGroup | None:
    permissions = state.permissions.get(group_id)
    return permissions.system if permissions is not None else None
