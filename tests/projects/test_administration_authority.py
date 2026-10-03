from datamodel_workflow.core.usage import ConnectionRoutingPolicy
from datamodel_workflow.projects.administration import (
    ProjectAccessDenied,
    ProjectActor,
    ProjectAdministrationPolicy,
    ProjectMember,
    require_permission,
    seed_project_state,
    update_configuration,
    update_member,
)
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import Permission, ProjectRole
import pytest
from datamodel_workflow.core.errors import InvalidRequest

ADMIN = ProjectActor(user_id="root", permission_level=2)


def initial(config):
    return seed_project_state(config, [{"id": "reader", "permission_level": 0}], ADMIN)


def rejection(code, operation):
    with pytest.raises(InvalidRequest) as caught:
        operation()
    assert caught.value.code == code


def test_settings_reject_repository_route_and_import_escalations():
    installed = ProjectConfig(
        connection_policy=ConnectionRoutingPolicy(allowed_routes=("local",)),
    )
    installed = installed.model_copy(
        update={
            "corpus_imports": installed.corpus_imports.model_copy(
                update={"enabled": False}
            )
        }
    )
    state = initial(installed)
    rejection(
        "project.config.repository",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(
                update={
                    "datamodel_source": state.config.datamodel_source.model_copy(
                        update={"repository": "other"}
                    )
                }
            ),
        ),
    )
    rejection(
        "project.config.connection_route",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(
                update={
                    "connection_policy": ConnectionRoutingPolicy(
                        allowed_routes=("local", "installation")
                    )
                }
            ),
        ),
    )
    rejection(
        "project.config.import_disabled",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(
                update={
                    "corpus_imports": installed.corpus_imports.model_copy(
                        update={"enabled": True}
                    )
                }
            ),
        ),
    )


def test_bootstrap_and_membership_changes_require_manage_permission():
    actor = ProjectActor(user_id="reader")
    installed = ProjectConfig()
    with pytest.raises(ProjectAccessDenied):
        seed_project_state(installed, [], actor)
    state = initial(installed)
    with pytest.raises(ProjectAccessDenied):
        update_member(
            state,
            installed,
            actor,
            ProjectMember(user_id="reader", role=ProjectRole.ADMIN),
        )
    with pytest.raises(ProjectAccessDenied):
        update_configuration(state, installed, actor, state.config)
    rejection(
        "project.members.limit",
        lambda: seed_project_state(
            installed,
            [{"id": "reader", "permission_level": 0}],
            ADMIN,
            ProjectAdministrationPolicy(max_members=1),
        ),
    )


def test_admin_role_is_scoped_without_global_promotion():
    installed = ProjectConfig()
    state = initial(installed)
    state = update_member(
        state, installed, ADMIN, ProjectMember(user_id="reader", role=ProjectRole.ADMIN)
    )
    actor = ProjectActor(user_id="reader", permission_level=1)
    require_permission(state, installed, actor, Permission.PROJECT_MANAGE)
    assert actor.permission_level == 1
