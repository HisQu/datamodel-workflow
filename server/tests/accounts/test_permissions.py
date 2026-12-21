"""The one permission decision `assess`, table-driven (FR-ACCESS-3; accounts.md "Groups as
permission sets", GS-1, GS-2, GS-5 and GS-6). Pure: no database. Fictional identifiers only.

Expected values come from the spec's tables, not from the code's: GS-2 says which actions
each permission covers, GS-5 what each starter group holds, GS-1 what the installation's
Administrators may do in every project."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import (
    Action,
    Block,
    CurationScope,
    Grant,
    GroupId,
    InstallationResource,
    ItemKindName,
    ItemResource,
    Permission,
    ProjectResource,
    ProjectState,
    Resource,
    SystemGroup,
)
from dmw.accounts.domain.assessment import AllowedBy, ProjectFacts, Subject, assess
from dmw.accounts.domain.permission_sets import PROJECT_GROUP_GRANTS, grants_of
from dmw.accounts.domain.permission_state import Holding, ProjectHoldings
from dmw.accounts.domain.permissions import ACTION_RESOURCE_KINDS, ResourceKind
from dmw.accounts.services.permission_groups.starter import starter_presets
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId

if TYPE_CHECKING:
    from dmw.accounts import AccessDecision

USER: Final = UserId.generate()
PROJECT: Final = ProjectId.generate()
WORKFLOW_KIND: Final = ItemKindName("workflow")
ONTOLOGY_KIND: Final = ItemKindName("ontology_module")

MEMBER: Final = Subject(user_id=USER, administrator=False, installation=False)
ADMINISTRATOR: Final = Subject(user_id=USER, administrator=True, installation=False)
"""In the installation's Administrators."""
INSTALLATION_ACCOUNT: Final = Subject(user_id=USER, administrator=True, installation=True)

INSTALLATION: Final = InstallationResource()
THE_PROJECT: Final = ProjectResource(PROJECT)
ANNOTATION_ITEM: Final = ItemResource(PROJECT, WORKFLOW_KIND, ItemId.generate())
EXTRACTION_ITEM: Final = ItemResource(PROJECT, WORKFLOW_KIND, ItemId.generate())
ONTOLOGY_ITEM: Final = ItemResource(PROJECT, ONTOLOGY_KIND, ItemId.generate())

ACTIVE: Final = ProjectFacts(
    project_id=PROJECT, state=ProjectState.ACTIVE, installation_owned=False
)
THE_CORE: Final = ProjectFacts(
    project_id=PROJECT, state=ProjectState.ACTIVE, installation_owned=True
)

STARTER: Final = starter_presets(frozenset({WORKFLOW_KIND, ONTOLOGY_KIND}))
STARTER_IDS: Final = {system: GroupId.generate() for system in STARTER}


def starter(system: SystemGroup) -> Holding:
    """What the project's starter group `system` gives its people: its preset, and View, which
    every group of a project gives there since #334 (GS-1, PRV-173)."""
    return Holding(STARTER_IDS[system], STARTER[system] | PROJECT_GROUP_GRANTS)


READERS: Final = starter(SystemGroup.READERS)
CONTRIBUTORS: Final = starter(SystemGroup.CONTRIBUTORS)
CURATORS: Final = starter(SystemGroup.CURATORS)
PROJECT_ADMINISTRATORS: Final = starter(SystemGroup.PROJECT_ADMINISTRATORS)
EVERYONE: Final = GroupId.generate()

PROJECT_ACTIONS: Final = frozenset(
    action for action, kind in ACTION_RESOURCE_KINDS.items() if kind is ResourceKind.PROJECT
)
VIEW_ACTIONS: Final = frozenset(
    {Action.READ_PROJECT, Action.READ_OTHERS_RUNS, Action.COMMENT, Action.READ_REPOSITORY}
)
"""What the Readers starter group allows: View, and See others' Runs, which every role held."""
PROPOSE_ACTIONS: Final = frozenset({Action.PROPOSE_CHANGE, Action.PUSH_REPOSITORY})
ADMINISTRATOR_ACTIONS: Final = frozenset(
    {
        Action.MAKE_RELEASE,
        Action.MANAGE_MEMBERS,
        Action.MANAGE_CURATORS,
        Action.MANAGE_PROJECT_SETTINGS,
        Action.DELETE_PROJECT,
    }
)


def decide(
    subject: Subject,
    action: Action,
    resource: Resource,
    *holdings: Holding,
    facts: ProjectFacts = ACTIVE,
    installation_holdings: tuple[Holding, ...] = (),
) -> AccessDecision:
    """`assess` with the project's facts and holdings given exactly for a project question."""
    in_project = not isinstance(resource, InstallationResource)
    return assess(
        subject,
        action,
        resource,
        project=facts if in_project else None,
        project_holdings=ProjectHoldings(holdings=holdings, item_curations=frozenset())
        if in_project
        else None,
        installation_holdings=installation_holdings,
    )


def allowed_in_the_project(subject: Subject, *holdings: Holding) -> frozenset[Action]:
    return frozenset(
        action
        for action in PROJECT_ACTIONS
        if decide(subject, action, THE_PROJECT, *holdings).allowed
    )


EVERYONE_CREATES_PROJECTS: Final = (Holding(EVERYONE, grants_of(Permission.CREATE_PROJECTS)),)
"""Everyone's "Create projects", which "members create projects" became (J-1, GS-10)."""


@pytest.mark.parametrize(
    ("subject", "action", "installation_holdings", "expected"),
    [
        (ADMINISTRATOR, Action.CREATE_PROJECT, (), True),
        (ADMINISTRATOR, Action.MANAGE_DELETED_PROJECTS, (), True),
        (MEMBER, Action.CREATE_PROJECT, EVERYONE_CREATES_PROJECTS, True),
        # Without Everyone's grant only administrators create projects (J-1).
        (MEMBER, Action.CREATE_PROJECT, (), False),
        (MEMBER, Action.MANAGE_ACCOUNTS, EVERYONE_CREATES_PROJECTS, False),
        (MEMBER, Action.MANAGE_DELETED_PROJECTS, EVERYONE_CREATES_PROJECTS, False),
        # An installation group of people's own may hold an installation permission (GS-1).
        (
            MEMBER,
            Action.MANAGE_SERVER_KEYS,
            (Holding(GroupId.generate(), grants_of(Permission.MANAGE_SERVER_KEYS)),),
            True,
        ),
        # Every signed-in person may report a problem with DMW (F13, GS-2).
        (MEMBER, Action.REPORT_PROBLEM, (), True),
    ],
)
def test_installation_actions_need_administrators_or_an_installation_groups_grant(
    subject: Subject,
    action: Action,
    installation_holdings: tuple[Holding, ...],
    *,
    expected: bool,
) -> None:
    decision = decide(subject, action, INSTALLATION, installation_holdings=installation_holdings)
    assert decision.allowed is expected


def test_a_member_who_creates_projects_through_everyone_is_told_so() -> None:
    allowed = decide(
        MEMBER, Action.CREATE_PROJECT, INSTALLATION, installation_holdings=EVERYONE_CREATES_PROJECTS
    )
    refused = decide(MEMBER, Action.CREATE_PROJECT, INSTALLATION)

    assert allowed.groups == (EVERYONE,)
    assert refused.refusal is not None
    assert refused.refusal.missing == Grant(Permission.CREATE_PROJECTS)


@pytest.mark.parametrize(
    ("holdings", "expected"),
    [
        pytest.param((READERS,), VIEW_ACTIONS, id="readers"),
        pytest.param((CONTRIBUTORS,), VIEW_ACTIONS | PROPOSE_ACTIONS, id="contributors"),
        pytest.param(
            (PROJECT_ADMINISTRATORS,),
            VIEW_ACTIONS | PROPOSE_ACTIONS | ADMINISTRATOR_ACTIONS,
            id="administrators",
        ),
        # Curators curate every kind (an item action) and see others' Runs. Since #334 they
        # also view, as every project group gives View (GS-1, GS-2); before, they got nothing.
        pytest.param((CURATORS,), VIEW_ACTIONS, id="curators"),
        # A person may do whatever any of their groups allows.
        pytest.param((READERS, CONTRIBUTORS), VIEW_ACTIONS | PROPOSE_ACTIONS, id="two groups"),
    ],
)
def test_each_starter_group_allows_what_the_spec_gives_it(
    holdings: tuple[Holding, ...], expected: frozenset[Action]
) -> None:
    """GS-5: Administrators (View, Propose, Releases, Manage people and groups, Change rules,
    Delete), Curators (Curate, See others' Runs and, since #334, View, as every project group
    gives it), Contributors (View, Propose), Readers (View); GS-2 names each one's actions."""
    assert allowed_in_the_project(MEMBER, *holdings) == expected


def test_curators_review_every_kind_and_the_projects_administrators_none() -> None:
    for item in (ANNOTATION_ITEM, ONTOLOGY_ITEM):
        assert decide(MEMBER, Action.REVIEW_CHANGE, item, READERS, CURATORS).allowed

    refused = decide(MEMBER, Action.REVIEW_CHANGE, ONTOLOGY_ITEM, PROJECT_ADMINISTRATORS)

    assert refused.refusal is not None
    assert refused.refusal.missing == Grant(Permission.CURATE, ONTOLOGY_KIND)


def test_curate_is_granted_per_item_kind() -> None:
    """A group curating workflows reviews every workflow and nothing else (FR-ACCESS-3)."""
    workflow_curators = Holding(
        GroupId.generate(), frozenset({Grant(Permission.CURATE, WORKFLOW_KIND)})
    )

    def review(item: ItemResource) -> bool:
        return decide(MEMBER, Action.REVIEW_CHANGE, item, READERS, workflow_curators).allowed

    assert review(ANNOTATION_ITEM)
    assert review(EXTRACTION_ITEM)
    assert not review(ONTOLOGY_ITEM)
    allowed = decide(MEMBER, Action.REVIEW_CHANGE, EXTRACTION_ITEM, READERS, workflow_curators)
    assert allowed.groups == (workflow_curators.group_id,)


def test_the_installations_administrators_manage_every_project_and_do_no_content_work() -> None:
    """GS-1: in every project they read and clone without comment, manage people and groups,
    change rules and delete (F121); everything else only through a group there (Q-29)."""
    manage = VIEW_ACTIONS - {Action.COMMENT} | {
        Action.MANAGE_MEMBERS,
        Action.MANAGE_CURATORS,
        Action.MANAGE_PROJECT_SETTINGS,
        Action.DELETE_PROJECT,
    }
    assert allowed_in_the_project(ADMINISTRATOR) == manage
    assert not decide(ADMINISTRATOR, Action.REVIEW_CHANGE, ANNOTATION_ITEM).allowed
    by_their_role = decide(ADMINISTRATOR, Action.DELETE_PROJECT, THE_PROJECT)
    assert by_their_role.allowed_by is AllowedBy.ADMINISTRATORS
    # In a group, they do what it allows, as anyone does.
    in_contributors = manage | VIEW_ACTIONS | PROPOSE_ACTIONS
    assert allowed_in_the_project(ADMINISTRATOR, CONTRIBUTORS) == in_contributors


@pytest.mark.parametrize(
    ("subject", "holdings", "expected"),
    [
        pytest.param(
            MEMBER,
            (READERS, Holding(GroupId.generate(), grants_of(Permission.SERVER_KEYS))),
            True,
            id="key group",
        ),
        # The project's Administrators don't hold the keys: their turns run on their own PC.
        pytest.param(MEMBER, (PROJECT_ADMINISTRATORS,), False, id="project administrators"),
        # The installation's Administrators manage the keys, and use them only through a group.
        pytest.param(ADMINISTRATOR, (), False, id="installation administrators"),
    ],
)
def test_only_people_a_group_lets_use_the_server_keys_use_them(
    subject: Subject, holdings: tuple[Holding, ...], *, expected: bool
) -> None:
    """Johannes, 2026-10-28: "only users that were added in the project settings to a group
    of people who are allowed to use paid server tokens … can use the Server" (GS-4)."""
    assert decide(subject, Action.USE_SERVER_KEYS, THE_PROJECT, *holdings).allowed is expected


@pytest.mark.parametrize(
    ("subject", "action", "expected"),
    [
        # The installation's Administrators read DMW's own project and its repository.
        (ADMINISTRATOR, Action.READ_PROJECT, True),
        (ADMINISTRATOR, Action.READ_REPOSITORY, True),
        # Nobody but the installation changes it, not even them (ADR-0037 D5).
        (ADMINISTRATOR, Action.PROPOSE_CHANGE, False),
        (ADMINISTRATOR, Action.MANAGE_MEMBERS, False),
        # Anyone else can't open it, whatever their groups there give (F62; BA11-01).
        (MEMBER, Action.READ_PROJECT, False),
        (MEMBER, Action.READ_REPOSITORY, False),
        (MEMBER, Action.COMMENT, False),
        (INSTALLATION_ACCOUNT, Action.PROPOSE_CHANGE, True),
    ],
)
def test_dmws_own_project_is_read_only_for_administrators(
    subject: Subject, action: Action, *, expected: bool
) -> None:
    decision = decide(subject, action, THE_PROJECT, PROJECT_ADMINISTRATORS, facts=THE_CORE)

    assert decision.allowed is expected
    if not expected:
        assert decision.refusal is not None
        assert decision.refusal.block is Block.DMW_CORE


def test_nobody_deletes_the_installations_own_project() -> None:
    """Not even the installation, which may change it (F121, ADR-0037 D5)."""
    for subject in (INSTALLATION_ACCOUNT, ADMINISTRATOR, MEMBER):
        refused = decide(
            subject, Action.DELETE_PROJECT, THE_PROJECT, PROJECT_ADMINISTRATORS, facts=THE_CORE
        )
        assert refused.refusal is not None
        assert refused.refusal.block is Block.NOT_DELETABLE


@pytest.mark.parametrize(
    "project_state", [ProjectState.DELETED, ProjectState.PURGING, ProjectState.PURGED]
)
@pytest.mark.parametrize("subject", [ADMINISTRATOR, MEMBER], ids=["administrator", "member"])
def test_a_deleted_project_allows_nobody_anything(
    project_state: ProjectState, subject: Subject
) -> None:
    gone = ProjectFacts(project_id=PROJECT, state=project_state, installation_owned=False)
    holdings = (PROJECT_ADMINISTRATORS, CURATORS)
    decisions = [
        *(
            decide(subject, action, THE_PROJECT, *holdings, facts=gone)
            for action in PROJECT_ACTIONS
        ),
        decide(subject, Action.REVIEW_CHANGE, ANNOTATION_ITEM, *holdings, facts=gone),
    ]

    assert not any(decision.allowed for decision in decisions)
    assert {decision.refusal.block for decision in decisions if decision.refusal} == {
        Block.PROJECT_NOT_ACTIVE
    }


def test_two_workflows_accept_reviews_only_from_their_own_item_curators() -> None:
    """FR-ACCESS-3's acceptance criterion: one person curates one item."""

    def may_review(item: ItemResource, curates: ItemResource) -> bool:
        holdings = ProjectHoldings(
            holdings=(READERS,),
            item_curations=frozenset({CurationScope(curates.item_kind, curates.item_id)}),
        )
        return assess(
            MEMBER,
            Action.REVIEW_CHANGE,
            item,
            project=ACTIVE,
            project_holdings=holdings,
            installation_holdings=(),
        ).allowed

    assert may_review(ANNOTATION_ITEM, ANNOTATION_ITEM)
    assert not may_review(ANNOTATION_ITEM, EXTRACTION_ITEM)
    assert may_review(EXTRACTION_ITEM, EXTRACTION_ITEM)
    assert not may_review(EXTRACTION_ITEM, ANNOTATION_ITEM)


OTHER_PROJECT: Final = ProjectFacts(
    project_id=ProjectId.generate(), state=ProjectState.ACTIVE, installation_owned=False
)


@pytest.mark.parametrize(
    ("action", "resource", "facts", "holdings"),
    [
        pytest.param(
            Action.CREATE_PROJECT, THE_PROJECT, ACTIVE, (), id="installation action on a project"
        ),
        pytest.param(Action.REVIEW_CHANGE, THE_PROJECT, ACTIVE, (), id="item action on a project"),
        pytest.param(Action.READ_PROJECT, THE_PROJECT, None, None, id="project without its facts"),
        pytest.param(
            Action.CREATE_PROJECT, INSTALLATION, ACTIVE, (), id="project facts outside a project"
        ),
        pytest.param(Action.READ_PROJECT, THE_PROJECT, OTHER_PROJECT, (), id="another project"),
    ],
)
def test_a_misused_question_raises_instead_of_answering(
    action: Action,
    resource: Resource,
    facts: ProjectFacts | None,
    holdings: tuple[Holding, ...] | None,
) -> None:
    with pytest.raises(DmwError) as raised:
        assess(
            MEMBER,
            action,
            resource,
            project=facts,
            project_holdings=None
            if holdings is None
            else ProjectHoldings(holdings=holdings, item_curations=frozenset()),
            installation_holdings=(),
        )

    assert raised.value.code is ErrorCode.INTERNAL_ERROR
