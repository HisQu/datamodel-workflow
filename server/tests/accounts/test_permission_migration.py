"""From roles to groups as permission sets (permissions revision 3, R3-6; accepted by Johannes
on 1 Nov 2026): the migration changes nobody's access, writes once, keeps every record of
today, and answers later changes alike in both models.

The proof compares the permission check of today (`can`) with the new one (`assess`) on
every question: each installation action, each project action in each project (a deleted one
and DMW's own included), and reviewing every kind and every item that has its own curator,
for every account. The world holds every shape of grant there is. Fictional data only."""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import GroupName, ItemKindName, ProjectRole
from dmw.accounts.domain.permission_mapping import (
    legacy_part,
    starter_group,
    with_group_part,
    with_kind_curations,
)
from dmw.accounts.domain.permission_migration import migrate
from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.accounts.domain.projects import CurationScope
from dmw.accounts.persistence.storage import ACCOUNTS_COLLECTION_NAMES
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.api.permission_groups_dry_run import dry_run_on
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, Group, Principal, Project, User
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_migration import LegacyPermissions
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.persistence.documents import Document
    from dmw.kernel.persistence.ports import DatabaseConnection

TOOL = ItemKindName("tool")
STEP = ItemKindName("step")
WORKFLOW = ItemKindName("workflow")
QUESTION = ItemKindName("competency_question")
NOW = datetime(2026, 11, 1, tzinfo=UTC)


@dataclass(frozen=True, slots=True, kw_only=True)
class _World:
    administrator: User
    register: Project
    letters: Project
    people: tuple[User, ...]
    """Everyone a test may change: never the creator or the installation."""
    installation_groups: tuple[Group, ...]
    reviewers: Group


async def _world(accounts: AccountsModule) -> _World:
    """Every shape of grant: own roles of each kind, an installation group nested in another
    with a role, curation and the server's keys, curation without a role, a project group,
    own curation of every kind, of one kind and of one item, release roles closed upwards,
    a deleted project, DMW's own project and a disabled account."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    register = await create_project(accounts, administrator, "Fictional register")
    letters = await create_project(accounts, administrator, "Fictional letters")
    drafts = await create_project(accounts, administrator, "Fictional drafts")
    await accounts.installation.own_dmw_project(None)
    lead = ProjectRole.PROJECT_ADMINISTRATOR
    bruno = await invite_and_accept(
        accounts, administrator, "bruno.lead", project=register, role=lead
    )
    clara = await invite_and_accept(
        accounts, administrator, "clara.reader", project=register, role=ProjectRole.READER
    )
    dora = await invite_and_accept(accounts, administrator, "dora.contributor", project=register)
    emil = await invite_and_accept(accounts, administrator, "emil.historian")
    hanna = await invite_and_accept(accounts, administrator, "hanna.student")
    olaf = await invite_and_accept(accounts, administrator, "olaf.outside")
    groups = accounts.groups
    historians = await groups.create(
        admin, GroupName("Fictional historians"), project_id=None, parent_id=None
    )
    students = await groups.create(
        admin, GroupName("Fictional students"), project_id=None, parent_id=historians.id
    )
    outsiders = await groups.create(
        admin, GroupName("Fictional outsiders"), project_id=None, parent_id=None
    )
    reviewers = await groups.create(
        admin, GroupName("Fictional reviewers"), project_id=register.id, parent_id=None
    )
    await groups.add_member(admin, historians.id, emil.id)
    await groups.add_member(admin, students.id, hanna.id)
    await groups.add_member(admin, outsiders.id, olaf.id)
    await groups.add_member(admin, reviewers.id, dora.id)
    await groups.give_role(admin, register.id, historians.id, ProjectRole.CONTRIBUTOR)
    await groups.set_curation(admin, register.id, historians.id, frozenset({TOOL}))
    await groups.set_curation(admin, register.id, outsiders.id, frozenset({STEP}))
    await groups.give_role(admin, register.id, reviewers.id, ProjectRole.READER)
    await groups.set_curation(admin, register.id, reviewers.id, frozenset({QUESTION}))
    await groups.give_role(admin, letters.id, students.id, lead)
    await accounts.members.add(admin, letters.id, user_id=emil.id, role=ProjectRole.READER)
    await accounts.curators.assign(admin, register.id, dora.id, CurationScope(STEP, None))
    await accounts.curators.assign(
        admin, register.id, clara.id, CurationScope(WORKFLOW, ItemId.generate())
    )
    [installation] = await accounts.installation_settings.history(admin, limit=1)
    await accounts.installation_settings.change(
        admin,
        replace(installation.settings, server_key_groups=frozenset({historians.id})),
        reason="Historians run agents on the server's keys.",
    )
    rules = await accounts.project_settings.in_force(register.id)
    await accounts.project_settings.change(
        admin,
        register.id,
        replace(
            rules,
            release_roles=frozenset({ProjectRole.CONTRIBUTOR, lead}),
            server_key_groups=frozenset({historians.id}),
        ),
        reason="Contributors release; historians use the server's keys.",
    )
    await accounts.members.add(admin, drafts.id, user_id=clara.id, role=ProjectRole.CONTRIBUTOR)
    await accounts.project_lifecycle.delete(admin, drafts.id, typed_name="Fictional drafts")
    await accounts.users.disable(admin, hanna.id)
    return _World(
        administrator=administrator,
        register=register,
        letters=letters,
        people=(bruno, clara, dora, emil, olaf),
        installation_groups=(historians, students, outsiders),
        reviewers=reviewers,
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_migration_changes_nobodys_access(accounts: AccountsModule) -> None:
    await _world(accounts)

    dry_run = await accounts.permission_migration.dry_run()

    assert dry_run.differences == ()
    assert dry_run.questions > 500
    assert dry_run.report.release_snapshots == ()


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_dry_run_command_writes_nothing(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """It runs on an installation's own database: not even the server's one-time start-up
    preparation may change a record there."""
    world = await _world(accounts)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        # A record that module A's start-up preparation would still change (PK-10's reset).
        await connection.document_collection(USERS_COLLECTION_NAME).update_one(
            {"_id": world.administrator.id.value},
            {
                "$set": {"preferences.personal_memory_policy": "keep"},
                "$unset": {"personal_memory_policy_reset": ""},
            },
        )
        before = await _every_record(connection)

        result = await dry_run_on(mongo_accounts_settings)

        assert result.differences == ()
        assert await _every_record(connection) == before


async def _every_record(connection: DatabaseConnection) -> dict[str, list[Document]]:
    return {
        name: await connection.document_collection(name).find_many(
            {}, sort=(("_id", SortDirection.ASCENDING),), limit=None
        )
        for name in ACCOUNTS_COLLECTION_NAMES
    }


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_applying_it_writes_once_and_keeps_every_record_of_today(
    accounts: AccountsModule,
) -> None:
    world = await _world(accounts)
    migration = accounts.permission_migration
    before = await migration.legacy()

    report = await migration.apply()
    stored = await migration.stored_state()
    again = await migration.apply()

    _, differences = await migration.compare(stored)
    assert differences == ()
    assert again == report
    assert await migration.stored_state() == stored
    after = await migration.legacy()
    assert after.memberships == before.memberships
    assert after.curator_assignments == before.curator_assignments
    assert after.group_grants == before.group_grants
    assert after.group_curations == before.group_curations
    assert after.rules == before.rules
    assert after.users == before.users
    assert set(before.groups) <= set(after.groups)
    assert set(before.group_members) <= set(after.group_members)
    administrators = stored.system_group(SystemGroup.ADMINISTRATORS)
    assert administrators is not None
    assert world.administrator.id in stored.members[administrators]
    curators = stored.system_group(SystemGroup.CURATORS, world.register.id)
    assert curators is not None
    assert stored.members[curators] == {world.administrator.id}


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_release_roles_not_closed_upwards_keep_todays_releasers_in_a_group(
    accounts: AccountsModule,
) -> None:
    world = await _world(accounts)
    admin = principal_of(world.administrator)
    rules = await accounts.project_settings.in_force(world.letters.id)
    await accounts.project_settings.change(
        admin,
        world.letters.id,
        replace(rules, release_roles=frozenset({ProjectRole.READER})),
        reason="Only readers release here.",
    )

    dry_run = await accounts.permission_migration.dry_run()

    assert dry_run.differences == ()
    assert dry_run.report.release_snapshots == (world.letters.id,)


# ---------------------------------------------------------------- later changes


@dataclass(slots=True)
class _Both:
    """Grant changes made the old way through module A's services, and the same change mapped
    to the new model, with what the old model holds that the mapping needs."""

    accounts: AccountsModule
    admin: Principal
    state: PermissionState
    release_roles: dict[ProjectId, frozenset[ProjectRole]]
    keyed: dict[ProjectId, frozenset[GroupId]]
    own_roles: dict[tuple[ProjectId, UserId], ProjectRole] = field(default_factory=dict)
    group_roles: dict[tuple[ProjectId, GroupId], ProjectRole] = field(default_factory=dict)
    group_kinds: dict[tuple[ProjectId, GroupId], frozenset[ItemKindName]] = field(
        default_factory=dict
    )
    own_kinds: dict[tuple[ProjectId, UserId], frozenset[ItemKindName]] = field(default_factory=dict)

    @classmethod
    def after(cls, accounts: AccountsModule, admin: Principal, legacy: LegacyPermissions) -> _Both:
        approved = legacy.installation.server_key_groups
        both = cls(
            accounts=accounts,
            admin=admin,
            state=migrate(legacy, actor=admin.user_id, at=NOW).state,
            release_roles={key: rules.release_roles for key, rules in legacy.rules.items()},
            keyed={key: rules.server_key_groups & approved for key, rules in legacy.rules.items()},
        )
        for membership in legacy.memberships:
            both.own_roles[(membership.project_id, membership.user_id)] = membership.role
        for grant in legacy.group_grants:
            both.group_roles[(grant.project_id, grant.group_id)] = grant.role
        for curation in legacy.group_curations:
            both.group_kinds[(curation.project_id, curation.group_id)] = curation.kinds
        for assignment in legacy.curator_assignments:
            key = (assignment.project_id, assignment.user_id)
            if assignment.scope.item_id is None:
                kinds = both.own_kinds.get(key, frozenset())
                both.own_kinds[key] = kinds | {assignment.scope.item_kind}
        return both

    async def add_member(self, project: Project, person: User, role: ProjectRole) -> None:
        await self.accounts.members.add(self.admin, project.id, user_id=person.id, role=role)
        self.own_roles[(project.id, person.id)] = role
        self.state = self.state.with_member(starter_group(self.state, project.id, role), person.id)

    async def change_role(self, project: Project, person: User, role: ProjectRole) -> None:
        await self.accounts.members.change_role(self.admin, project.id, person.id, role)
        before = self.own_roles[(project.id, person.id)]
        self.state = self.state.without_member(
            starter_group(self.state, project.id, before), person.id
        )
        self.state = self.state.with_member(starter_group(self.state, project.id, role), person.id)
        self.own_roles[(project.id, person.id)] = role

    async def remove_member(self, project: Project, person: User) -> None:
        """Leaving takes the person's own curation in the project with it."""
        await self.accounts.members.remove(self.admin, project.id, person.id)
        role = self.own_roles.pop((project.id, person.id))
        self.own_kinds.pop((project.id, person.id), None)
        state = self.state.without_member(starter_group(self.state, project.id, role), person.id)
        state = self._curating(state, project, person, frozenset())
        self.state = state.with_item_curations(project.id, person.id, frozenset())

    async def switch_group_role(self, project: Project, group: Group, role: ProjectRole) -> None:
        key = (project.id, group.id)
        if self.group_roles.get(key) is role:
            await self.accounts.groups.take_role(self.admin, project.id, group.id)
            self.group_roles.pop(key)
        else:
            await self.accounts.groups.give_role(self.admin, project.id, group.id, role)
            self.group_roles[key] = role
        self._group_part(project, group)

    async def set_group_curation(
        self, project: Project, group: Group, kinds: frozenset[ItemKindName]
    ) -> None:
        if kinds == self.group_kinds.get((project.id, group.id), frozenset()):
            return
        await self.accounts.groups.set_curation(self.admin, project.id, group.id, kinds)
        self.group_kinds[(project.id, group.id)] = kinds
        self._group_part(project, group)

    async def assign_kind(self, project: Project, person: User, kind: ItemKindName) -> None:
        key = (project.id, person.id)
        if kind in self.own_kinds.get(key, frozenset()):
            return
        await self.accounts.curators.assign(
            self.admin, project.id, person.id, CurationScope(kind, None)
        )
        self.own_kinds[key] = self.own_kinds.get(key, frozenset()) | {kind}
        self.state = self._curating(self.state, project, person, self.own_kinds[key])

    async def add_to_group(self, group: Group, person: User) -> None:
        if person.id in self.state.members.get(group.id, frozenset()):
            return
        await self.accounts.groups.add_member(self.admin, group.id, person.id)
        self.state = self.state.with_member(group.id, person.id)

    def _group_part(self, project: Project, group: Group) -> None:
        part = legacy_part(
            self.group_roles.get((project.id, group.id)),
            self.group_kinds.get((project.id, group.id), frozenset()),
            release_roles=self.release_roles[project.id],
            server_keys=group.id in self.keyed[project.id],
        )
        self.state = with_group_part(
            self.state, project.id, group.id, part, actor=self.admin.user_id, at=NOW
        )

    def _curating(
        self,
        state: PermissionState,
        project: Project,
        person: User,
        kinds: frozenset[ItemKindName],
    ) -> PermissionState:
        return with_kind_curations(
            state,
            project.id,
            person.id,
            kinds,
            curatable_kinds=TEST_CURATABLE_ITEM_KINDS,
            actor=self.admin.user_id,
            at=NOW,
        )


async def _change(both: _Both, world: _World, chance: random.Random) -> None:
    """One change the old services accept, chosen at random."""
    project = chance.choice((world.register, world.letters))
    person = chance.choice(world.people)
    member = (project.id, person.id) in both.own_roles
    groups = [*world.installation_groups, *([world.reviewers] if project is world.register else [])]
    group = chance.choice(groups)
    role = chance.choice(list(ProjectRole))
    kinds = sorted(TEST_CURATABLE_ITEM_KINDS, key=lambda kind: kind.name)
    match chance.randrange(7):
        case 0 if not member:
            await both.add_member(project, person, role)
        case 1 if member and both.own_roles[(project.id, person.id)] is not role:
            await both.change_role(project, person, role)
        case 2 if member:
            await both.remove_member(project, person)
        case 3:
            await both.switch_group_role(project, group, role)
        case 4:
            await both.set_group_curation(
                project, group, frozenset(chance.sample(kinds, chance.randrange(3)))
            )
        case 5 if member:
            await both.assign_kind(project, person, chance.choice(kinds))
        case 6 if group.project_id is None:
            await both.add_to_group(group, person)
        case _:
            pass


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_changes_after_the_migration_answer_alike_in_both_models(
    accounts: AccountsModule,
) -> None:
    """Grant changes made the old way and mapped to the new model: after every few, both
    checks answer every question alike. Release roles and the server's keys stay as set."""
    world = await _world(accounts)
    migration = accounts.permission_migration
    both = _Both.after(accounts, principal_of(world.administrator), await migration.legacy())
    chance = random.Random(20261101)  # noqa: S311 - a reproducible sequence, no secret

    for step in range(24):
        await _change(both, world, chance)
        if step % 4 == 3:
            _, differences = await migration.compare(both.state)
            assert differences == (), f"after step {step}"
