"""The pure permission function `can`, table-driven (FR-ACCESS-3)."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.accounts import (
    RULED_ACTIONS,
    AccountRole,
    Action,
    CurationScope,
    GroupId,
    InstallationResource,
    ItemKindName,
    ItemResource,
    MemberPermissions,
    Principal,
    ProjectAccess,
    ProjectResource,
    ProjectRole,
    ProjectState,
    Resource,
    can,
)
from dmw.accounts.domain.permissions import permitted_actions
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId

USER: Final = UserId.generate()
PROJECT: Final = ProjectId.generate()
WORKFLOW_KIND: Final = ItemKindName("workflow")
ONTOLOGY_KIND: Final = ItemKindName("ontology_module")
ANNOTATION_WORKFLOW: Final = ItemId.generate()
EXTRACTION_WORKFLOW: Final = ItemId.generate()

ADMINISTRATOR: Final = Principal(user_id=USER, account_role=AccountRole.ADMINISTRATOR)
MEMBER: Final = Principal(user_id=USER, account_role=AccountRole.MEMBER)

INSTALLATION: Final = InstallationResource()
THE_PROJECT: Final = ProjectResource(PROJECT)
ANNOTATION_ITEM: Final = ItemResource(PROJECT, WORKFLOW_KIND, ANNOTATION_WORKFLOW)
EXTRACTION_ITEM: Final = ItemResource(PROJECT, WORKFLOW_KIND, EXTRACTION_WORKFLOW)
ONTOLOGY_ITEM: Final = ItemResource(PROJECT, ONTOLOGY_KIND, ItemId.generate())

CURATES_ANNOTATION_WORKFLOW: Final = CurationScope(WORKFLOW_KIND, ANNOTATION_WORKFLOW)
CURATES_EVERY_WORKFLOW: Final = CurationScope(WORKFLOW_KIND, None)

MEMBERS_CREATE_PROJECTS: Final = MemberPermissions(create_projects=True)
"""The configuration defaults (J-1)."""
ONLY_ADMINISTRATORS_CREATE_PROJECTS: Final = MemberPermissions(create_projects=False)


def access(
    role: ProjectRole | None, *scopes: CurationScope, project_id: ProjectId = PROJECT
) -> ProjectAccess:
    return ProjectAccess(
        project_id=project_id, user_id=USER, role=role, curation_scopes=frozenset(scopes)
    )


NON_MEMBER: Final = access(None)
READER: Final = access(ProjectRole.READER)
CONTRIBUTOR: Final = access(ProjectRole.CONTRIBUTOR)
PROJECT_ADMINISTRATOR: Final = access(ProjectRole.PROJECT_ADMINISTRATOR)


@pytest.mark.parametrize(
    ("principal", "action", "resource", "project_access", "expected"),
    [
        # The installation: administrators; members create projects by default (J-1).
        (ADMINISTRATOR, Action.CREATE_PROJECT, INSTALLATION, None, True),
        (ADMINISTRATOR, Action.MANAGE_ACCOUNTS, INSTALLATION, None, True),
        (MEMBER, Action.CREATE_PROJECT, INSTALLATION, None, True),
        (MEMBER, Action.MANAGE_ACCOUNTS, INSTALLATION, None, False),
        # A project, by project role.
        (MEMBER, Action.READ_PROJECT, THE_PROJECT, NON_MEMBER, False),
        (MEMBER, Action.READ_PROJECT, THE_PROJECT, READER, True),
        (MEMBER, Action.COMMENT, THE_PROJECT, READER, True),
        (MEMBER, Action.PROPOSE_CHANGE, THE_PROJECT, READER, False),
        (MEMBER, Action.PROPOSE_CHANGE, THE_PROJECT, CONTRIBUTOR, True),
        (MEMBER, Action.MANAGE_MEMBERS, THE_PROJECT, CONTRIBUTOR, False),
        (MEMBER, Action.MANAGE_MEMBERS, THE_PROJECT, PROJECT_ADMINISTRATOR, True),
        (MEMBER, Action.MANAGE_CURATORS, THE_PROJECT, PROJECT_ADMINISTRATOR, True),
        # Administrators manage and read every project, but content work needs a membership.
        (ADMINISTRATOR, Action.READ_PROJECT, THE_PROJECT, NON_MEMBER, True),
        (ADMINISTRATOR, Action.MANAGE_MEMBERS, THE_PROJECT, NON_MEMBER, True),
        (ADMINISTRATOR, Action.MANAGE_CURATORS, THE_PROJECT, NON_MEMBER, True),
        (ADMINISTRATOR, Action.PROPOSE_CHANGE, THE_PROJECT, NON_MEMBER, False),
        (ADMINISTRATOR, Action.COMMENT, THE_PROJECT, NON_MEMBER, False),
        (ADMINISTRATOR, Action.PROPOSE_CHANGE, THE_PROJECT, CONTRIBUTOR, True),
        # Deleting: administrators and the project's own administrators (F121); restoring
        # and purging: administrators.
        (ADMINISTRATOR, Action.DELETE_PROJECT, THE_PROJECT, NON_MEMBER, True),
        (MEMBER, Action.DELETE_PROJECT, THE_PROJECT, PROJECT_ADMINISTRATOR, True),
        (MEMBER, Action.DELETE_PROJECT, THE_PROJECT, CONTRIBUTOR, False),
        (ADMINISTRATOR, Action.MANAGE_DELETED_PROJECTS, INSTALLATION, None, True),
        (MEMBER, Action.MANAGE_DELETED_PROJECTS, INSTALLATION, None, False),
        # Reviewing an item needs a covering curation scope, whatever the role.
        (MEMBER, Action.REVIEW_CHANGE, ANNOTATION_ITEM, PROJECT_ADMINISTRATOR, False),
        (ADMINISTRATOR, Action.REVIEW_CHANGE, ANNOTATION_ITEM, NON_MEMBER, False),
        (
            MEMBER,
            Action.REVIEW_CHANGE,
            ANNOTATION_ITEM,
            access(None, CURATES_EVERY_WORKFLOW),
            False,
        ),
        (
            MEMBER,
            Action.REVIEW_CHANGE,
            ANNOTATION_ITEM,
            access(ProjectRole.READER, CURATES_ANNOTATION_WORKFLOW),
            True,
        ),
        (
            MEMBER,
            Action.REVIEW_CHANGE,
            EXTRACTION_ITEM,
            access(ProjectRole.READER, CURATES_ANNOTATION_WORKFLOW),
            False,
        ),
        (
            MEMBER,
            Action.REVIEW_CHANGE,
            EXTRACTION_ITEM,
            access(ProjectRole.READER, CURATES_EVERY_WORKFLOW),
            True,
        ),
        (
            MEMBER,
            Action.REVIEW_CHANGE,
            ONTOLOGY_ITEM,
            access(ProjectRole.READER, CURATES_EVERY_WORKFLOW),
            False,
        ),
    ],
)
def test_can(
    principal: Principal,
    action: Action,
    resource: Resource,
    project_access: ProjectAccess | None,
    *,
    expected: bool,
) -> None:
    members = MEMBERS_CREATE_PROJECTS if isinstance(resource, InstallationResource) else None
    assert can(principal, action, resource, project_access, members) is expected


def test_an_installation_can_reserve_project_creation_for_administrators() -> None:
    permissions = ONLY_ADMINISTRATORS_CREATE_PROJECTS

    assert not can(MEMBER, Action.CREATE_PROJECT, INSTALLATION, None, permissions)
    assert can(ADMINISTRATOR, Action.CREATE_PROJECT, INSTALLATION, None, permissions)


def test_two_workflows_accept_reviews_only_from_their_own_curators() -> None:
    """FR-ACCESS-3's acceptance criterion."""
    annotation_curator = access(ProjectRole.CONTRIBUTOR, CURATES_ANNOTATION_WORKFLOW)
    extraction_curator = access(
        ProjectRole.CONTRIBUTOR, CurationScope(WORKFLOW_KIND, EXTRACTION_WORKFLOW)
    )

    def may_review(item: ItemResource, curator: ProjectAccess) -> bool:
        return can(MEMBER, Action.REVIEW_CHANGE, item, curator, None)

    assert may_review(ANNOTATION_ITEM, annotation_curator)
    assert not may_review(ANNOTATION_ITEM, extraction_curator)
    assert may_review(EXTRACTION_ITEM, extraction_curator)
    assert not may_review(EXTRACTION_ITEM, annotation_curator)


@pytest.mark.parametrize(
    ("action", "resource", "project_access"),
    [
        pytest.param(
            Action.CREATE_PROJECT, THE_PROJECT, READER, id="installation action on a project"
        ),
        pytest.param(Action.REVIEW_CHANGE, THE_PROJECT, READER, id="item action on a project"),
        pytest.param(Action.READ_PROJECT, THE_PROJECT, None, id="project without access"),
        pytest.param(Action.CREATE_PROJECT, INSTALLATION, READER, id="access outside a project"),
        pytest.param(
            Action.READ_PROJECT,
            THE_PROJECT,
            access(ProjectRole.READER, project_id=ProjectId.generate()),
            id="access of another project",
        ),
    ],
)
def test_a_misused_question_raises_instead_of_answering(
    action: Action, resource: Resource, project_access: ProjectAccess | None
) -> None:
    members = MEMBERS_CREATE_PROJECTS if isinstance(resource, InstallationResource) else None
    with pytest.raises(DmwError) as raised:
        can(MEMBER, action, resource, project_access, members)

    assert raised.value.code is ErrorCode.INTERNAL_ERROR


RULE_ROLES: Final = frozenset({ProjectRole.PROJECT_ADMINISTRATOR})
"""A rule naming project administrators, as the shipped `release_roles` (F17)."""


@pytest.mark.parametrize("action", sorted(RULED_ACTIONS))
@pytest.mark.parametrize(
    ("principal", "role", "rule_roles", "expected"),
    [
        (MEMBER, ProjectRole.PROJECT_ADMINISTRATOR, RULE_ROLES, True),
        (MEMBER, ProjectRole.CONTRIBUTOR, RULE_ROLES, False),
        (MEMBER, ProjectRole.CONTRIBUTOR, RULE_ROLES | {ProjectRole.CONTRIBUTOR}, True),
        (MEMBER, ProjectRole.PROJECT_ADMINISTRATOR, frozenset({ProjectRole.CONTRIBUTOR}), False),
        # Account administrators manage every project but take ruled actions only as members.
        (ADMINISTRATOR, None, RULE_ROLES, False),
    ],
)
def test_the_project_rules_name_the_roles_of_each_ruled_action(
    action: Action,
    principal: Principal,
    role: ProjectRole | None,
    rule_roles: frozenset[ProjectRole],
    expected: bool,  # noqa: FBT001 - a table column
) -> None:
    """Making releases (F17), and keeping, editing and approving project memories
    (ADR-0031 D5): each rule names its own roles."""
    project_access = ProjectAccess(
        project_id=PROJECT,
        user_id=USER,
        role=role,
        curation_scopes=frozenset(),
        rule_roles={action: rule_roles},
    )

    assert can(principal, action, THE_PROJECT, project_access, None) is expected


@pytest.mark.parametrize("action", sorted(RULED_ACTIONS))
def test_a_ruled_action_without_the_rules_is_a_misused_question(action: Action) -> None:
    with pytest.raises(DmwError) as raised:
        can(MEMBER, action, THE_PROJECT, PROJECT_ADMINISTRATOR, None)

    assert raised.value.code is ErrorCode.INTERNAL_ERROR


SERVER_KEY_GROUP: Final = GroupId.generate()
"""The group a project's rule `server_key_groups` names (MA-C4)."""


@pytest.mark.parametrize(
    ("principal", "role", "group_ids", "expected"),
    [
        (MEMBER, ProjectRole.READER, frozenset({SERVER_KEY_GROUP}), True),
        # A project administrator is not in the group: their turns run on their own PC.
        (MEMBER, ProjectRole.PROJECT_ADMINISTRATOR, frozenset({GroupId.generate()}), False),
        (MEMBER, ProjectRole.CONTRIBUTOR, frozenset(), False),
        # In the group, but no member of the project.
        (MEMBER, None, frozenset({SERVER_KEY_GROUP}), False),
        # Account administrators manage the keys but use them only as group members.
        (ADMINISTRATOR, None, frozenset(), False),
    ],
)
def test_only_members_of_a_named_group_use_the_server_keys(
    principal: Principal,
    role: ProjectRole | None,
    group_ids: frozenset[GroupId],
    *,
    expected: bool,
) -> None:
    """Johannes, 2026-10-28: "only users that were added in the project settings to a group
    of people who are allowed to use paid server tokens … can use the Server"."""
    project_access = ProjectAccess(
        project_id=PROJECT,
        user_id=USER,
        role=role,
        curation_scopes=frozenset(),
        group_ids=group_ids,
        rule_groups={Action.USE_SERVER_KEYS: frozenset({SERVER_KEY_GROUP})},
    )

    assert can(principal, Action.USE_SERVER_KEYS, THE_PROJECT, project_access, None) is expected


def test_a_group_ruled_action_without_the_rules_is_a_misused_question() -> None:
    with pytest.raises(DmwError) as raised:
        can(MEMBER, Action.USE_SERVER_KEYS, THE_PROJECT, PROJECT_ADMINISTRATOR, None)

    assert raised.value.code is ErrorCode.INTERNAL_ERROR


def test_member_permissions_are_given_exactly_for_the_installation() -> None:
    with pytest.raises(DmwError):
        can(MEMBER, Action.READ_PROJECT, THE_PROJECT, READER, MEMBERS_CREATE_PROJECTS)
    with pytest.raises(DmwError):
        can(MEMBER, Action.CREATE_PROJECT, INSTALLATION, None, None)


THE_CORE_AS_ITS_ADMINISTRATOR: Final = ProjectAccess(
    project_id=PROJECT,
    user_id=USER,
    role=ProjectRole.PROJECT_ADMINISTRATOR,
    curation_scopes=frozenset(),
    release_only=True,
)


@pytest.mark.parametrize(
    ("principal", "action", "expected"),
    [
        # Account administrators read the core and its repository; nobody changes it.
        (ADMINISTRATOR, Action.READ_PROJECT, True),
        (ADMINISTRATOR, Action.READ_REPOSITORY, True),
        (ADMINISTRATOR, Action.PROPOSE_CHANGE, False),
        (ADMINISTRATOR, Action.MANAGE_MEMBERS, False),
        # Anyone else can't open it, whatever role they hold there (F62; BA11-01).
        (MEMBER, Action.READ_PROJECT, False),
        (MEMBER, Action.READ_REPOSITORY, False),
        (MEMBER, Action.COMMENT, False),
    ],
)
def test_the_core_is_for_account_administrators_only(
    principal: Principal, action: Action, *, expected: bool
) -> None:
    assert can(principal, action, THE_PROJECT, THE_CORE_AS_ITS_ADMINISTRATOR, None) is expected


@pytest.mark.parametrize(
    "project_state", [ProjectState.DELETED, ProjectState.PURGING, ProjectState.PURGED]
)
def test_a_deleted_project_grants_nobody_anything(project_state: ProjectState) -> None:
    held = ProjectAccess(
        project_id=PROJECT,
        user_id=USER,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
        curation_scopes=frozenset({CURATES_EVERY_WORKFLOW}),
        project_state=project_state,
    )
    for principal in (ADMINISTRATOR, MEMBER):
        assert permitted_actions(principal, THE_PROJECT, held, None) == frozenset()
        assert not can(principal, Action.REVIEW_CHANGE, ANNOTATION_ITEM, held, None)


def test_nobody_deletes_the_installations_own_project() -> None:
    """Not even the installation, which may change it (F121, ADR-0037 D5)."""
    the_core_as_the_installation = ProjectAccess(
        project_id=PROJECT,
        user_id=USER,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
        curation_scopes=frozenset(),
        deletable=False,
    )
    assert can(
        ADMINISTRATOR, Action.MANAGE_MEMBERS, THE_PROJECT, the_core_as_the_installation, None
    )
    assert not can(
        ADMINISTRATOR, Action.DELETE_PROJECT, THE_PROJECT, the_core_as_the_installation, None
    )
