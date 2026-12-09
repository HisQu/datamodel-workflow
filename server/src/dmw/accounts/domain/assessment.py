"""`assess`: who may do what in permissions revision 3, and why (accounts.md "Groups as
permission sets"; accepted by Johannes on 1 Nov 2026).

One pure function decides every action, as `can` does today, and says why: the groups that
allow it, or the refusal, which is a block or the grant that is missing. The access panel,
refusals and requests read this one answer, so none of them decides again (R3-5). The API
serves it as the shared decision shape `{action, allowed, refusal}` (SOT-02, D-1).

The order of the checks is `can`'s, so both answer alike over migrated records: a project
that isn't active allows nothing; DMW's own project can't be deleted and only DMW's updates
change it; the installation's Administrators may manage every project; everything else needs
a grant, and every project grant counts only for someone who may view the project.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, override

from dmw.accounts.domain.permission_sets import (
    ADMINISTRATOR_ACTIONS_IN_EVERY_PROJECT,
    ADMINISTRATOR_ACTIONS_IN_THE_CORE,
    PERMISSION_OF_ACTION,
    Grant,
    Permission,
)
from dmw.accounts.domain.permissions import (
    ACTION_RESOURCE_KINDS,
    Action,
    InstallationResource,
    ItemResource,
    ProjectResource,
    resource_kind_of,
)
from dmw.accounts.domain.project_lifecycle import ProjectState
from dmw.kernel.action_decisions import DecisionRefusal, PermissionRefusal, RefusalConcern
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_state import Holding, ProjectHoldings
    from dmw.accounts.domain.permissions import Resource
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class Subject:
    """Whom a question is about. `administrator`: in the installation's Administrators.
    `installation`: the installation's own account, which alone changes DMW's own project."""

    user_id: UserId
    administrator: bool
    installation: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectFacts:
    project_id: ProjectId
    state: ProjectState
    installation_owned: bool
    """DMW's own project: never deleted, changed only by DMW's updates (ADR-0037 D5)."""


class Block(DecisionRefusal):
    """What stops an action whatever anyone holds: module A's own refusal codes, which only
    it serves (SOT-02 slice 3). A missing grant is the kernel's `PermissionRefusal`."""

    PROJECT_NOT_ACTIVE = "project_not_active"
    NOT_DELETABLE = "not_deletable"
    DMW_CORE = "dmw_core"

    @property
    @override
    def concern(self) -> RefusalConcern:
        """Where the project is, not who the person is: the action isn't offered."""
        return RefusalConcern.STATE


class AllowedBy(StrEnum):
    """Sources that are none of the person's groups."""

    EVERY_SIGNED_IN_PERSON = "every_signed_in_person"
    ADMINISTRATORS = "administrators"
    ITEM_CURATOR = "item_curator"


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessRefusal:
    """Why not: a block, or the grant that is missing (for Curate, with its item kind)."""

    block: Block | None = None
    missing: Grant | None = None

    def __post_init__(self) -> None:
        if (self.block is None) is (self.missing is None):
            raise _defect(reason="A refusal is a block or a missing grant, exactly one.")

    @property
    def code(self) -> Block | PermissionRefusal:
        """The code every module serves (SOT-02): the block, or a missing permission."""
        return self.block if self.block is not None else PermissionRefusal.MISSING_PERMISSION


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessDecision:
    """The answer to one question: allowed, by these groups or this source; or refused."""

    action: Action
    allowed: bool
    groups: tuple[GroupId, ...] = ()
    allowed_by: AllowedBy | None = None
    refusal: AccessRefusal | None = None

    def __post_init__(self) -> None:
        if self.allowed is (self.refusal is not None):
            raise _defect(reason="A decision is allowed, or refused with a refusal.")


def assess(  # noqa: PLR0913 - the question and what it is asked over
    subject: Subject,
    action: Action,
    resource: Resource,
    *,
    project: ProjectFacts | None,
    project_holdings: ProjectHoldings | None,
    installation_holdings: tuple[Holding, ...],
) -> AccessDecision:
    """Whether `subject` may take `action` on `resource`, and why. `project` and
    `project_holdings` are given exactly for a resource in a project."""
    _check_question(action, resource, project, project_holdings)
    match resource:
        case InstallationResource():
            return _installation_decision(subject, action, installation_holdings)
        case ProjectResource() | ItemResource():
            if project is None or project_holdings is None:  # checked above
                raise _defect(reason="A project question needs the project and the holdings.")
            return _blocked(subject, action, resource, project) or _project_decision(
                action, resource, project_holdings
            )


def _allowed(
    action: Action, groups: tuple[GroupId, ...] = (), by: AllowedBy | None = None
) -> AccessDecision:
    return AccessDecision(action=action, allowed=True, groups=groups, allowed_by=by)


def _refused(
    action: Action, *, block: Block | None = None, missing: Grant | None = None
) -> AccessDecision:
    return AccessDecision(
        action=action, allowed=False, refusal=AccessRefusal(block=block, missing=missing)
    )


def _installation_decision(
    subject: Subject, action: Action, holdings: tuple[Holding, ...]
) -> AccessDecision:
    if action is Action.REPORT_PROBLEM:
        return _allowed(action, by=AllowedBy.EVERY_SIGNED_IN_PERSON)
    if subject.administrator:
        return _allowed(action, by=AllowedBy.ADMINISTRATORS)
    grant = Grant(PERMISSION_OF_ACTION[action])
    holders = tuple(holding.group_id for holding in holdings if grant in holding.grants)
    return _allowed(action, holders) if holders else _refused(action, missing=grant)


def _blocked(
    subject: Subject,
    action: Action,
    resource: ProjectResource | ItemResource,
    project: ProjectFacts,
) -> AccessDecision | None:
    """The project's own state, before anything anyone holds; and the installation's
    Administrators, who may manage every project without a group in it."""
    if project.state is not ProjectState.ACTIVE:
        return _refused(action, block=Block.PROJECT_NOT_ACTIVE)
    if action is Action.DELETE_PROJECT and project.installation_owned:
        return _refused(action, block=Block.NOT_DELETABLE)
    if project.installation_owned and not subject.installation:
        if subject.administrator and action in ADMINISTRATOR_ACTIONS_IN_THE_CORE:
            return _allowed(action, by=AllowedBy.ADMINISTRATORS)
        return _refused(action, block=Block.DMW_CORE)
    if (
        subject.administrator
        and isinstance(resource, ProjectResource)
        and action in ADMINISTRATOR_ACTIONS_IN_EVERY_PROJECT
    ):
        return _allowed(action, by=AllowedBy.ADMINISTRATORS)
    return None


def _project_decision(
    action: Action, resource: ProjectResource | ItemResource, holdings: ProjectHoldings
) -> AccessDecision:
    """From here on, only what the person holds decides."""
    view = Grant(Permission.VIEW)
    if not holdings.holders(view):
        return _refused(action, missing=view)
    if isinstance(resource, ItemResource):
        grant = Grant(Permission.CURATE, resource.item_kind)
        curators = holdings.holders(grant)
        if curators:
            return _allowed(action, curators)
        if any(
            scope.covers(resource.item_kind, resource.item_id) for scope in holdings.item_curations
        ):
            return _allowed(action, by=AllowedBy.ITEM_CURATOR)
        return _refused(action, missing=grant)
    grant = Grant(PERMISSION_OF_ACTION[action])
    holders = holdings.holders(grant)
    if not holders and action is Action.READ_OTHERS_RUNS:
        # Curators review others' work, so they see every Run whatever their groups say.
        holders = tuple(
            holding.group_id
            for holding in holdings.holdings
            if any(held.permission is Permission.CURATE for held in holding.grants)
        )
    return _allowed(action, holders) if holders else _refused(action, missing=grant)


def _check_question(
    action: Action,
    resource: Resource,
    project: ProjectFacts | None,
    project_holdings: ProjectHoldings | None,
) -> None:
    """A wrong question is a defect, as in `can`: it raises rather than answering."""
    if ACTION_RESOURCE_KINDS[action] is not resource_kind_of(resource):
        raise _defect(reason=f"Action '{action}' applies to a {ACTION_RESOURCE_KINDS[action]}.")
    in_project = not isinstance(resource, InstallationResource)
    if in_project is not (project is not None and project_holdings is not None):
        raise _defect(reason="Project facts and holdings are given exactly for a project question.")
    if (
        project is not None
        and isinstance(resource, ProjectResource | ItemResource)
        and project.project_id != resource.project_id
    ):
        raise _defect(reason="The project facts belong to another project.")


def _defect(*, reason: str) -> DmwError:
    return DmwError(ErrorCode.INTERNAL_ERROR, f"Permission assessment misused: {reason}")
