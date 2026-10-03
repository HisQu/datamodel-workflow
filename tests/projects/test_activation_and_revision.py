import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.projects.administration import (
    ProjectAccessDenied,
    ProjectActor,
    ProjectMember,
    ProjectRevision,
    require_permission,
    granted_permissions,
    revision_sha256,
    seed_project_state,
    state_with_members,
)
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import (
    Permission,
    ProjectRole,
    effective_permissions,
)


@pytest.mark.parametrize(
    "level,managed,member_permissions,expected",
    [
        (2, False, None, tuple(Permission)),
        (2, True, (), tuple(Permission)),
        (0, False, None, (Permission.CORPUS_READ,)),
        (
            0,
            True,
            tuple(
                permission
                for permission in Permission
                if permission != Permission.PROJECT_MANAGE
            ),
            (Permission.CORPUS_READ,),
        ),
        (
            1,
            False,
            None,
            (
                Permission.CORPUS_READ,
                Permission.WORKFLOW_RUN,
                Permission.RESULT_REVIEW,
                Permission.RESULT_ACCEPT,
                Permission.ONTOLOGY_PUBLISH,
            ),
        ),
        (
            1,
            True,
            (Permission.CORPUS_READ, Permission.RESULT_REVIEW),
            (Permission.CORPUS_READ, Permission.RESULT_REVIEW),
        ),
        (1, True, (), ()),
        (1, True, None, ()),
    ],
)
def test_actor_grants_match_each_enforced_permission_and_denial_message(
    level, managed, member_permissions, expected
):
    installed = ProjectConfig(
        corpus_policy=CorpusPolicy(read_user_ids=("u",), edit_user_ids=())
    )
    members = (ProjectMember(user_id="root", role=ProjectRole.ADMIN),)
    if member_permissions is not None:
        members += (
            ProjectMember(
                user_id="u", role=ProjectRole.CURATOR, permissions=member_permissions
            ),
        )
    state = state_with_members(installed, members) if managed else None
    actor = ProjectActor(user_id="u", permission_level=level)
    assert granted_permissions(state, installed, actor) == frozenset(expected)
    for permission in Permission:
        if permission in expected:
            require_permission(state, installed, actor, permission)
        else:
            with pytest.raises(ProjectAccessDenied) as denied:
                require_permission(state, installed, actor, permission)
            assert denied.value.code == "project.access_denied"
            assert str(denied.value) == (
                "Site activation is required for project tasks"
                if level < 1 and permission != Permission.CORPUS_READ
                else "Project permission is required"
            )


@pytest.mark.parametrize(
    "permission",
    [
        Permission.WORKFLOW_RUN,
        Permission.RESULT_REVIEW,
        Permission.RESULT_ACCEPT,
        Permission.ONTOLOGY_PUBLISH,
    ],
)
def test_unmanaged_activated_users_keep_existing_task_rights(permission):
    installed = ProjectConfig(
        corpus_policy=CorpusPolicy(read_user_ids=("u",), edit_user_ids=())
    )
    require_permission(
        None, installed, ProjectActor(user_id="u", permission_level=1), permission
    )
    with pytest.raises(ProjectAccessDenied):
        require_permission(
            None,
            installed,
            ProjectActor(user_id="blocked", permission_level=1),
            permission,
        )


@pytest.mark.parametrize(
    "permission",
    [
        Permission.CORPUS_EDIT,
        Permission.PROJECT_MANAGE,
        Permission.WORKFLOW_RUN,
        Permission.RESULT_REVIEW,
        Permission.RESULT_ACCEPT,
        Permission.ONTOLOGY_PUBLISH,
    ],
)
def test_project_roles_do_not_activate_site_accounts(permission):
    installed = ProjectConfig()
    state = state_with_members(
        installed, (ProjectMember(user_id="u", role=ProjectRole.ADMIN),)
    )
    with pytest.raises(ProjectAccessDenied) as caught:
        require_permission(
            state, installed, ProjectActor(user_id="u", permission_level=0), permission
        )
    assert caught.value.code == "project.access_denied"
    require_permission(
        state,
        installed,
        ProjectActor(user_id="u", permission_level=0),
        Permission.CORPUS_READ,
    )


@pytest.mark.parametrize(
    "overrides", [(), (Permission.CORPUS_READ,), tuple(Permission)]
)
def test_admin_overrides_are_always_rejected(overrides):
    from datamodel_workflow.core.errors import InvalidRequest

    with pytest.raises(InvalidRequest) as caught:
        ProjectMember(user_id="u", role=ProjectRole.ADMIN, permissions=overrides)
    assert caught.value.code == "project.members.admin_permissions"


def test_bootstrap_curators_preserve_installed_edit_denial():
    installed = ProjectConfig(
        corpus_policy=CorpusPolicy(read_user_ids=("u",), edit_user_ids=())
    )
    state = seed_project_state(
        installed,
        [{"id": "u", "permission_level": 1}],
        ProjectActor(user_id="root", permission_level=2),
    )
    member = next(item for item in state.members if item.user_id == "u")
    assert member.role == ProjectRole.CURATOR
    assert Permission.RESULT_ACCEPT in effective_permissions(member)
    assert Permission.CORPUS_EDIT not in effective_permissions(member)
    assert "u" not in state.config.corpus_policy.edit_user_ids


def test_revision_rejects_payload_tampering():
    state = seed_project_state(
        ProjectConfig(), [], ProjectActor(user_id="root", permission_level=2)
    )
    provisional = ProjectRevision.model_construct(
        project_id="rg",
        revision=1,
        state=state,
        parent_sha256=None,
        sha256="0" * 64,
        operation_id="op",
        request_sha256="1" * 64,
        actor_id="root",
        reason="Bootstrap",
        created_at=datetime.now(UTC),
    )
    payload = provisional.model_dump(mode="json")
    payload["sha256"] = revision_sha256(payload)
    ProjectRevision.model_validate_json(json.dumps(payload))
    payload["reason"] = "Tampered"
    with pytest.raises(ValidationError, match="Revision hash"):
        ProjectRevision.model_validate_json(json.dumps(payload))
