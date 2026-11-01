"""The records of an installation from before groups as permission sets (permissions revision
3), written straight to storage, as an installation that hasn't moved yet holds them: own
roles, groups given roles and curation, curator assignments, release roles, server-key groups
and approvals. Every shape of grant there is, with fictional people only.

The module the world is written through has not run its start-up preparation, so the move
hasn't happened; a test runs it itself (`dry_run`, `apply`, or the preparation).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING

from dmw.accounts import (
    AccountRole,
    AccountState,
    DisplayName,
    GroupName,
    ItemKindName,
    ProjectName,
    ProjectRole,
    User,
)
from dmw.accounts.domain.groups import Group, GroupCuration, GroupGrant, GroupMember
from dmw.accounts.domain.identifiers import CuratorAssignmentId, GroupId
from dmw.accounts.domain.installation_settings import (
    InstallationSettings,
    InstallationSettingsRecord,
)
from dmw.accounts.domain.project_lifecycle import (
    ProjectDeletion,
    ProjectEvent,
    ProjectState,
    ProjectTransition,
)
from dmw.accounts.domain.project_settings import ProjectSettingsChange
from dmw.accounts.domain.projects import CurationScope, CuratorAssignment, Membership, Project
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.accounts.support import TEST_CURATABLE_ITEM_KINDS, email

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts import AccountsModule
    from dmw.accounts.persistence.storage import MongoAccountRecords

TOOL = ItemKindName("tool")
STEP = ItemKindName("step")
WORKFLOW = ItemKindName("workflow")
QUESTION = ItemKindName("competency_question")


@dataclass(frozen=True, slots=True, kw_only=True)
class LegacyWorld:
    administrator: User
    register: Project
    letters: Project
    people: tuple[User, ...]
    installation_groups: tuple[Group, ...]
    reviewers: Group


@dataclass(slots=True)
class _Writer:
    records: MongoAccountRecords
    accounts: AccountsModule
    now: datetime
    first_start: InstallationSettings
    """The configured settings, which hold until a record exists."""

    async def person(self, local: str, *, administrator: bool = False) -> User:
        user = User(
            id=UserId.generate(),
            email=email(local),
            display_name=DisplayName(local.replace(".", " ").title()),
            account_role=AccountRole.ADMINISTRATOR if administrator else AccountRole.MEMBER,
            state=AccountState.ACTIVE,
            created_at=self.now,
            email_verified=True,
        )
        await self.records.users.insert(user, None, first_administrator=administrator)
        return user

    async def project(self, name: str, creator: User) -> Project:
        """As project creation was: the creator a project administrator and curator of every
        kind (`creator_curates`), and the installation's default rules."""
        project = Project(
            id=ProjectId.generate(),
            name=ProjectName(name),
            created_by=creator.id,
            created_at=self.now,
        )
        await self.records.projects.insert(project)
        await self.role(project, creator, ProjectRole.PROJECT_ADMINISTRATOR)
        for kind in sorted(TEST_CURATABLE_ITEM_KINDS, key=str):
            await self.curate(project, creator, CurationScope(kind, None), actor=creator)
        await self.accounts.project_settings.record_new_project(project.id, actor=creator.id)
        return project

    async def role(self, project: Project, user: User, role: ProjectRole) -> None:
        await self.records.memberships.insert(
            Membership(
                project_id=project.id,
                user_id=user.id,
                role=role,
                added_by=project.created_by,
                added_at=self.now,
            )
        )

    async def curate(
        self, project: Project, user: User, scope: CurationScope, *, actor: User
    ) -> None:
        await self.records.curator_assignments.insert(
            CuratorAssignment(
                id=CuratorAssignmentId.generate(),
                project_id=project.id,
                user_id=user.id,
                scope=scope,
                assigned_by=actor.id,
                assigned_at=self.now,
            )
        )

    async def group(
        self, name: str, actor: User, *, project: Project | None = None, parent: Group | None = None
    ) -> Group:
        group = Group(
            id=GroupId.generate(),
            name=GroupName(name),
            project_id=project.id if project is not None else None,
            parent_id=parent.id if parent is not None else None,
            created_by=actor.id,
            created_at=self.now,
        )
        await self.records.groups.insert(group)
        return group

    async def member(self, group: Group, user: User, actor: User) -> None:
        await self.records.group_members.insert(
            GroupMember(group_id=group.id, user_id=user.id, added_by=actor.id, added_at=self.now)
        )

    async def group_role(
        self, project: Project, group: Group, role: ProjectRole, actor: User
    ) -> None:
        await self.records.group_grants.insert(
            GroupGrant(
                project_id=project.id,
                group_id=group.id,
                role=role,
                granted_by=actor.id,
                granted_at=self.now,
            )
        )

    async def group_curation(
        self, project: Project, group: Group, kinds: frozenset[ItemKindName], actor: User
    ) -> None:
        await self.records.group_curations.put(
            GroupCuration(
                project_id=project.id,
                group_id=group.id,
                kinds=kinds,
                granted_by=actor.id,
                granted_at=self.now,
            )
        )

    async def rules(
        self,
        project: Project,
        actor: User,
        *,
        release_roles: frozenset[ProjectRole],
        server_key_groups: frozenset[GroupId] | None = None,
    ) -> None:
        """A rules record with these rules changed, as the rules form wrote them then."""
        current = await self.accounts.project_settings.in_force(project.id)
        changed = replace(
            current,
            release_roles=release_roles,
            server_key_groups=current.server_key_groups
            if server_key_groups is None
            else server_key_groups,
        )
        await self.accounts.permission_history.settings_recorded(
            project.id,
            ProjectSettingsChange(
                settings=changed,
                changed=current.changed_rules(changed),
                reason="Set as the installation had it before the move.",
            ),
            actor=actor.id,
        )

    async def approve_server_key_groups(self, groups: frozenset[GroupId], actor: User) -> None:
        await self.records.permission_events.insert_installation_settings(
            InstallationSettingsRecord(
                settings=replace(self.first_start, server_key_groups=groups),
                changed=frozenset(),
                reason="Approved before the move.",
                actor=actor.id,
                at=self.now,
            )
        )

    async def delete(self, project: Project, actor: User) -> None:
        await self.records.projects.change_state(
            project.id,
            expected=ProjectState.ACTIVE,
            target=ProjectState.DELETED,
            deletion=ProjectDeletion(
                deleted_by=actor.id,
                deleted_at=self.now,
                purgeable_from=self.now + timedelta(days=30),
            ),
            transition=ProjectTransition(event=ProjectEvent.DELETE, actor=actor.id, at=self.now),
        )


async def legacy_world(
    accounts: AccountsModule,
    records: MongoAccountRecords,
    now: datetime,
    first_start: InstallationSettings,
) -> LegacyWorld:
    """Every shape of grant: own roles of each kind, an installation group nested in another
    with a role, curation and the server's keys, curation without a role, a project group,
    own curation of every kind, of one kind and of one item, release roles closed upwards,
    a deleted project, DMW's own project and a disabled account."""
    write = _Writer(records, accounts, now, first_start)
    ada = await write.person("ada.admin", administrator=True)
    register = await write.project("Fictional register", ada)
    letters = await write.project("Fictional letters", ada)
    drafts = await write.project("Fictional drafts", ada)
    installation = await accounts.installation.account()
    dmw = await write.project("DMW", installation)
    await records.projects.adopt(dmw.id, ProjectName("DMW"))
    bruno = await write.person("bruno.lead")
    clara = await write.person("clara.reader")
    dora = await write.person("dora.contributor")
    emil = await write.person("emil.historian")
    hanna = await write.person("hanna.student")
    olaf = await write.person("olaf.outside")
    await write.role(register, bruno, ProjectRole.PROJECT_ADMINISTRATOR)
    await write.role(register, clara, ProjectRole.READER)
    await write.role(register, dora, ProjectRole.CONTRIBUTOR)
    historians = await write.group("Fictional historians", ada)
    students = await write.group("Fictional students", ada, parent=historians)
    outsiders = await write.group("Fictional outsiders", ada)
    reviewers = await write.group("Fictional reviewers", ada, project=register)
    await write.member(historians, emil, ada)
    await write.member(students, hanna, ada)
    await write.member(outsiders, olaf, ada)
    await write.member(reviewers, dora, ada)
    await write.group_role(register, historians, ProjectRole.CONTRIBUTOR, ada)
    await write.group_curation(register, historians, frozenset({TOOL}), ada)
    await write.group_curation(register, outsiders, frozenset({STEP}), ada)
    await write.group_role(register, reviewers, ProjectRole.READER, ada)
    await write.group_curation(register, reviewers, frozenset({QUESTION}), ada)
    await write.group_role(letters, students, ProjectRole.PROJECT_ADMINISTRATOR, ada)
    await write.role(letters, emil, ProjectRole.READER)
    await write.curate(register, dora, CurationScope(STEP, None), actor=ada)
    await write.curate(register, clara, CurationScope(WORKFLOW, ItemId.generate()), actor=ada)
    await write.approve_server_key_groups(frozenset({historians.id}), ada)
    await write.rules(
        register,
        ada,
        release_roles=frozenset({ProjectRole.CONTRIBUTOR, ProjectRole.PROJECT_ADMINISTRATOR}),
        server_key_groups=frozenset({historians.id}),
    )
    await write.role(drafts, clara, ProjectRole.CONTRIBUTOR)
    await write.delete(drafts, ada)
    await records.users.change_state(
        hanna.id, expected=AccountState.ACTIVE, target=AccountState.DISABLED
    )
    return LegacyWorld(
        administrator=ada,
        register=register,
        letters=letters,
        people=(bruno, clara, dora, emil, olaf),
        installation_groups=(historians, students, outsiders),
        reviewers=reviewers,
    )


async def release_only_by_readers(
    accounts: AccountsModule,
    records: MongoAccountRecords,
    world: LegacyWorld,
    now: datetime,
    first_start: InstallationSettings,
) -> None:
    """Release roles that aren't closed upwards, which no group's grants can say."""
    await _Writer(records, accounts, now, first_start).rules(
        world.letters, world.administrator, release_roles=frozenset({ProjectRole.READER})
    )
