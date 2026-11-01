"""`PermissionMigration`: from roles to groups as permission sets (permissions revision 3,
R3-6), and the proof that nobody gains or loses a thing (accepted by Johannes, 1 Nov 2026).

- `dry_run` reads today's records, maps them (`migrate`) and compares every decision of the
  one permission check today (`AccessControl.can`) with the new `assess` over the mapped
  state, for every account, including the installation's and inactive ones: each
  installation action; each project action in each project, deleted ones and DMW's own
  included; reviewing each kind and each item that has its own curator; and the four-eyes
  fact for tools. It writes nothing.
- `apply` writes the mapped state once, record by record, each with an identifier derived
  from what it stands for, so a run stopped part way is finished by the next. It only adds:
  every record of today stays as it is. Then it marks the migration done.
- `stored_state` reads the new records back, for the proof on a disposable copy and for the
  switch to `assess` in the next slice.

Until that switch, `can` decides and nothing runs `apply` but the proofs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.assessment import ProjectFacts, Subject, assess
from dmw.accounts.domain.groups import GroupMember
from dmw.accounts.domain.permission_mapping import MIGRATION_NAME
from dmw.accounts.domain.permission_migration import LegacyPermissions, MigrationReport, migrate
from dmw.accounts.domain.permission_sets import Grant, Permission
from dmw.accounts.domain.permission_state import PermissionState
from dmw.accounts.domain.permissions import (
    ACTION_RESOURCE_KINDS,
    Action,
    InstallationResource,
    ItemResource,
    Principal,
    ProjectResource,
    ResourceKind,
)
from dmw.accounts.domain.project_settings import executable_items_need_second_reviewer
from dmw.accounts.domain.users import AccountRole
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.projects import CurationScope, Project
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.project_settings import ProjectSettingsService
    from dmw.accounts.services.rules_in_force import RulesInForce
    from dmw.kernel.ids import ProjectId, UserId

_INSTALLATION_ACTIONS = tuple(
    action for action, kind in ACTION_RESOURCE_KINDS.items() if kind is ResourceKind.INSTALLATION
)
_PROJECT_ACTIONS = tuple(
    action for action, kind in ACTION_RESOURCE_KINDS.items() if kind is ResourceKind.PROJECT
)


@dataclass(frozen=True, slots=True, kw_only=True)
class DecisionDifference:
    """One question the two checks answer differently. Identifiers only, never a name. No
    account: the project's four-eyes fact, which `action` is `review_change` for."""

    user_id: UserId | None
    action: Action
    project_id: ProjectId | None
    item_kind: str | None
    today: bool
    migrated: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class PermissionGroupsDryRun:
    report: MigrationReport
    questions: int
    """How many questions both checks answered."""
    differences: tuple[DecisionDifference, ...]


@final
class PermissionMigration:
    __slots__ = (
        "_access",
        "_clock",
        "_curatable_kinds",
        "_installed",
        "_project_settings",
        "_rules",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - the readers it compares
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        installed: InstalledSettings,
        rules: RulesInForce,
        project_settings: ProjectSettingsService,
        curatable_kinds: frozenset[ItemKindName],
        clock: Clock,
    ) -> None:
        self._storage = storage
        self._access = access
        self._installed = installed
        self._rules = rules
        self._project_settings = project_settings
        self._curatable_kinds = curatable_kinds
        self._clock = clock

    async def dry_run(self) -> PermissionGroupsDryRun:
        """Map today's records and compare every decision; write nothing."""
        actor = await self._actor()
        if actor is None:  # an installation without accounts has nothing to map yet
            empty = MigrationReport(projects=0, release_snapshots=(), renamed_groups=())
            return PermissionGroupsDryRun(report=empty, questions=0, differences=())
        migrated = migrate(await self.legacy(), actor=actor, at=self._clock.now())
        questions, differences = await self.compare(migrated.state)
        return PermissionGroupsDryRun(
            report=migrated.report, questions=questions, differences=differences
        )

    async def apply(self) -> MigrationReport | None:
        """Write the mapped state once; the report, or None for an installation without
        accounts, which has nothing to map yet."""
        done = await self._storage.permission_migrations.applied(MIGRATION_NAME)
        if done is not None:
            return done
        actor = await self._actor()
        if actor is None:
            return None
        at = self._clock.now()
        migrated = migrate(await self.legacy(), actor=actor, at=at)
        await self._write(migrated.state, actor=actor, at=at)
        await self._storage.permission_migrations.mark_applied(
            MIGRATION_NAME, migrated.report, at=at
        )
        return migrated.report

    async def legacy(self) -> LegacyPermissions:
        """Today's records that decide who may do what."""
        storage = self._storage
        projects = await storage.projects.list_by_ids(None)
        groups = await storage.groups.list_installation_groups()
        memberships = []
        assignments = []
        grants = []
        curations = []
        for project in projects:
            groups += await storage.groups.list_project_groups(project.id)
            memberships += await storage.memberships.list_for_project(project.id)
            assignments += await storage.curator_assignments.list_for(project.id)
            grants += await storage.group_grants.list_for_project(project.id)
            curations += await storage.group_curations.list_for_project(project.id)
        return LegacyPermissions(
            users=tuple(await self._accounts()),
            projects=tuple(projects),
            memberships=tuple(memberships),
            curator_assignments=tuple(assignments),
            groups=tuple(groups),
            group_members=tuple(await storage.group_members.list_for(group.id for group in groups)),
            group_grants=tuple(grants),
            group_curations=tuple(curations),
            rules={project.id: await self._rules.of(project.id) for project in projects},
            installation=await self._installed.current(),
            curatable_kinds=self._curatable_kinds,
        )

    async def stored_state(self) -> PermissionState:
        """The new records as one value."""
        storage = self._storage
        projects = await storage.projects.list_by_ids(None)
        groups = await storage.groups.list_installation_groups()
        item_curations: dict[tuple[ProjectId, UserId], frozenset[CurationScope]] = {}
        for project in projects:
            groups += await storage.groups.list_project_groups(project.id)
            for assignment in await storage.curator_assignments.list_for(project.id):
                if assignment.scope.item_id is not None:
                    key = (project.id, assignment.user_id)
                    item_curations[key] = item_curations.get(key, frozenset()) | {assignment.scope}
        members: dict[GroupId, frozenset[UserId]] = {group.id: frozenset() for group in groups}
        for member in await storage.group_members.list_for(group.id for group in groups):
            members[member.group_id] = members[member.group_id] | {member.user_id}
        return PermissionState(
            groups={group.id: group for group in groups},
            permissions={
                permissions.group_id: permissions
                for permissions in await storage.group_permissions.list_all()
            },
            members=members,
            inclusions={
                (inclusion.project_id, inclusion.group_id): inclusion
                for inclusion in await storage.group_inclusions.list_all()
            },
            orders={order.project_id: order for order in await storage.group_orders.list_all()},
            item_curations=item_curations,
        )

    async def compare(self, state: PermissionState) -> tuple[int, tuple[DecisionDifference, ...]]:
        """Ask both checks every question; how many there were, and where they differ."""
        accounts = await self._accounts()
        installation = await self._storage.users.find_installation()
        projects = await self._storage.projects.list_by_ids(None)
        questions = 0
        differences: list[DecisionDifference] = []
        for account in accounts:
            principal = Principal(user_id=account.id, account_role=account.account_role)
            subject = Subject(
                user_id=account.id,
                administrator=state.is_administrator(account.id),
                installation=installation is not None and account.id == installation.id,
            )
            for action in _INSTALLATION_ACTIONS:
                questions += 1
                today = await self._access.can(principal, action, InstallationResource())
                migrated = assess(
                    subject,
                    action,
                    InstallationResource(),
                    project=None,
                    project_holdings=None,
                    installation_holdings=state.installation_holdings(account.id),
                ).allowed
                if today is not migrated:
                    differences.append(
                        DecisionDifference(
                            user_id=account.id,
                            action=action,
                            project_id=None,
                            item_kind=None,
                            today=today,
                            migrated=migrated,
                        )
                    )
            for project in projects:
                counted, found = await self._compare_in(state, principal, subject, project)
                questions += counted
                differences += found
        for project in projects:
            questions += 1
            today, migrated = await self._four_eyes(state, project, accounts, installation)
            if today is not migrated:
                differences.append(
                    DecisionDifference(
                        user_id=None,
                        action=Action.REVIEW_CHANGE,
                        project_id=project.id,
                        item_kind="four_eyes",
                        today=today,
                        migrated=migrated,
                    )
                )
        return questions, tuple(differences)

    async def _compare_in(
        self, state: PermissionState, principal: Principal, subject: Subject, project: Project
    ) -> tuple[int, list[DecisionDifference]]:
        facts = ProjectFacts(
            project_id=project.id,
            state=project.state,
            installation_owned=project.installation_owned,
        )
        holdings = state.project_holdings(subject.user_id, project.id)
        resources: list[ProjectResource | ItemResource] = [
            ProjectResource(project.id) for _ in _PROJECT_ACTIONS
        ]
        actions: list[Action] = list(_PROJECT_ACTIONS)
        for kind, item_id in self._items(state, project.id):
            resources.append(ItemResource(project_id=project.id, item_kind=kind, item_id=item_id))
            actions.append(Action.REVIEW_CHANGE)
        differences: list[DecisionDifference] = []
        for action, resource in zip(actions, resources, strict=True):
            today = await self._access.can(principal, action, resource)
            migrated = assess(
                subject,
                action,
                resource,
                project=facts,
                project_holdings=holdings,
                installation_holdings=(),
            ).allowed
            if today is not migrated:
                differences.append(
                    DecisionDifference(
                        user_id=subject.user_id,
                        action=action,
                        project_id=project.id,
                        item_kind=resource.item_kind.name
                        if isinstance(resource, ItemResource)
                        else None,
                        today=today,
                        migrated=migrated,
                    )
                )
        return len(actions), differences

    def _items(
        self, state: PermissionState, project_id: ProjectId
    ) -> list[tuple[ItemKindName, ItemId]]:
        """A new item of every kind anyone curates or could curate, and every item that has
        its own curator."""
        kinds = set(self._curatable_kinds)
        for permissions in state.permissions.values():
            kinds |= {grant.kind for grant in permissions.grants if grant.kind is not None}
        for inclusion in state.inclusions.values():
            kinds |= {grant.kind for grant in inclusion.overrides if grant.kind is not None}
        items = [(kind, ItemId.generate()) for kind in sorted(kinds, key=lambda kind: kind.name)]
        for (curated_in, _), scopes in state.item_curations.items():
            if curated_in == project_id:
                items += [
                    (scope.item_kind, scope.item_id)
                    for scope in scopes
                    if scope.item_id is not None
                ]
        return items

    async def _four_eyes(
        self,
        state: PermissionState,
        project: Project,
        accounts: list[User],
        installation: User | None,
    ) -> tuple[bool, bool]:
        """Whether tools need a second reviewer, today and as counted from the new state:
        people who may view the project through their groups, the installation left out."""
        today = await self._project_settings.executable_items_need_second_reviewer(project.id)
        view = Grant(Permission.VIEW)
        people = {
            account.id
            for account in accounts
            if (installation is None or account.id != installation.id)
            and state.project_holdings(account.id, project.id).holders(view)
        }
        migrated = executable_items_need_second_reviewer(
            await self._rules.of(project.id), member_count=len(people)
        )
        return today, migrated

    async def _write(self, state: PermissionState, *, actor: UserId, at: datetime) -> None:
        storage = self._storage
        for group in state.groups.values():
            await storage.groups.insert(group)
        for permissions in state.permissions.values():
            await storage.group_permissions.insert(permissions)
        for group_id, people in state.members.items():
            for user_id in sorted(people, key=str):
                await storage.group_members.insert(
                    GroupMember(group_id=group_id, user_id=user_id, added_by=actor, added_at=at)
                )
        for inclusion in state.inclusions.values():
            await storage.group_inclusions.insert(inclusion)
        for order in state.orders.values():
            await storage.group_orders.insert(order)

    async def _accounts(self) -> list[User]:
        """Every account: people's and the installation's own."""
        accounts = await self._storage.users.list_all()
        installation = await self._storage.users.find_installation()
        return [*accounts, installation] if installation is not None else accounts

    async def _actor(self) -> UserId | None:
        """Who signs the records the migration makes: the installation, or else the first
        administrator; nobody in an installation without accounts."""
        installation = await self._storage.users.find_installation()
        if installation is not None:
            return installation.id
        administrators = [
            account
            for account in await self._storage.users.list_all()
            if account.account_role is AccountRole.ADMINISTRATOR
        ]
        return administrators[0].id if administrators else None
