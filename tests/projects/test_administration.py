from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.usage import (
    ResourceUsagePolicy,
    UsagePolicy,
)
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.projects.administration import (
    ProjectAccessDenied,
    ProjectActor,
    ProjectAdministrationPolicy,
    ProjectMember,
    ProjectRevision,
    ProjectState,
    remove_member,
    require_permission,
    revision_sha256,
    seed_project_state,
    update_configuration,
    update_member,
)
from datamodel_workflow.projects.config import ProjectConfig, StoreCheckConfig
from datamodel_workflow.projects.permissions import (
    Permission,
    ProjectRole,
    effective_permissions,
)


ADMIN = ProjectActor(user_id="root", permission_level=2)


def initial(config=None):
    config = config or ProjectConfig()
    return seed_project_state(
        config,
        [
            {"id": "reader", "permission_level": 0},
            {"id": "editor", "permission_level": 1},
        ],
        ADMIN,
    )


def rejection(code, operation):
    with pytest.raises(InvalidRequest) as caught:
        operation()
    assert caught.value.code == code


def test_seed_honors_installed_grants_and_never_edits_accounts():
    accounts = [
        {"id": "reader", "permission_level": 0},
        {"id": "editor", "permission_level": 1},
        {"id": "blocked", "permission_level": 1},
    ]
    config = ProjectConfig(
        corpus_policy=CorpusPolicy(
            read_user_ids=("reader", "editor"), edit_user_ids=("editor",)
        )
    )
    state = seed_project_state(config, accounts, ADMIN)
    assert state.config.corpus_policy.read_user_ids == ("editor", "reader", "root")
    assert state.config.corpus_policy.edit_user_ids == ("editor", "root")
    assert accounts[-1]["permission_level"] == 1
    assert {member.user_id for member in state.members} == {"reader", "editor", "root"}


@pytest.mark.parametrize("role", list(ProjectRole))
def test_presets_have_coherent_read_access(role):
    permissions = effective_permissions(ProjectMember(user_id="member", role=role))
    assert Permission.CORPUS_READ in permissions
    assert (Permission.PROJECT_MANAGE in permissions) == (role == ProjectRole.ADMIN)


def test_explicit_overrides_are_replacements_and_admin_always_has_everything():
    member = ProjectMember(
        user_id="reviewer",
        role=ProjectRole.RESEARCHER,
        permissions=(Permission.CORPUS_READ, Permission.RESULT_REVIEW),
    )
    assert effective_permissions(member) == {
        Permission.CORPUS_READ,
        Permission.RESULT_REVIEW,
    }
    assert effective_permissions(
        ProjectMember(user_id="admin", role=ProjectRole.ADMIN)
    ) == set(Permission)
    rejection(
        "project.members.admin_permissions",
        lambda: ProjectMember(user_id="admin", role=ProjectRole.ADMIN, permissions=()),
    )


@pytest.mark.parametrize(
    "permissions,code",
    [
        (
            (Permission.CORPUS_READ, Permission.PROJECT_MANAGE),
            "project.members.manage_requires_admin",
        ),
        ((Permission.WORKFLOW_RUN,), "project.members.read_required"),
        (
            (Permission.CORPUS_READ, Permission.CORPUS_READ),
            "project.members.permissions_duplicate",
        ),
    ],
)
def test_bad_overrides_have_stable_codes(permissions, code):
    rejection(
        code,
        lambda: ProjectMember(
            user_id="member", role=ProjectRole.READER, permissions=permissions
        ),
    )


def test_managed_membership_is_authoritative_and_global_admin_can_recover():
    config = ProjectConfig()
    state = initial(config)
    with pytest.raises(ProjectAccessDenied) as caught:
        require_permission(
            state,
            config,
            ProjectActor(user_id="unknown", permission_level=1),
            Permission.CORPUS_READ,
        )
    assert caught.value.code == "project.access_denied"
    require_permission(state, config, ADMIN, Permission.PROJECT_MANAGE)
    with pytest.raises(ProjectAccessDenied):
        require_permission(
            state, config, ProjectActor(user_id="reader"), Permission.WORKFLOW_RUN
        )
    require_permission(
        state,
        config,
        ProjectActor(user_id="editor", permission_level=1),
        Permission.WORKFLOW_RUN,
    )


def test_member_updates_derive_grants_and_protect_last_admin():
    config = ProjectConfig()
    state = initial(config)
    revised = update_member(
        state, config, ADMIN, ProjectMember(user_id="reader", role=ProjectRole.CURATOR)
    )
    assert "reader" in revised.config.corpus_policy.edit_user_ids
    revised = remove_member(revised, config, ADMIN, "editor")
    assert "editor" not in revised.config.corpus_policy.read_user_ids
    rejection(
        "project.members.last_admin",
        lambda: remove_member(revised, config, ADMIN, "root"),
    )
    rejection(
        "project.members.last_admin",
        lambda: update_member(
            revised,
            config,
            ADMIN,
            ProjectMember(user_id="root", role=ProjectRole.READER),
        ),
    )
    rejection(
        "project.members.not_found",
        lambda: remove_member(revised, config, ADMIN, "unknown"),
    )
    rejection(
        "project.members.limit",
        lambda: update_member(
            state,
            config,
            ADMIN,
            ProjectMember(user_id="new", role=ProjectRole.READER),
            ProjectAdministrationPolicy(max_members=3),
        ),
    )


def test_state_rejects_grants_not_derived_from_members():
    state = initial()
    rejection(
        "project.members.grants_mismatch",
        lambda: ProjectState(config=ProjectConfig(), members=state.members),
    )
    with pytest.raises(ValidationError):
        ProjectMember.model_validate_json('{"user_id":"u","role":"owner"}')


def test_settings_preserve_identity_and_do_not_copy_arbitrary_grants():
    installed = ProjectConfig()
    state = initial(installed)
    rejection(
        "project.config.identity",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(update={"corpus_id": "other"}),
        ),
    )
    rejection(
        "project.config.grants_managed",
        lambda: update_configuration(state, installed, ADMIN, installed),
    )
    revised = update_configuration(
        state,
        installed,
        ADMIN,
        state.config.model_copy(
            update={
                "corpus_policy": state.config.corpus_policy.model_copy(
                    update={"max_characters": 100}
                )
            }
        ),
    )
    assert revised.config.corpus_policy.max_characters == 100
    assert revised.members == state.members


def test_resource_limits_cannot_exceed_installation_or_be_removed():
    installed = ProjectConfig(
        corpus_policy=CorpusPolicy(max_characters=100),
        usage_limits=ResourceUsagePolicy(
            project=UsagePolicy(
                max_calls=10, max_estimated_tokens=100, max_output_tokens=20
            )
        ),
    )
    state = initial(installed)
    rejection(
        "project.config.corpus_limit",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(
                update={
                    "corpus_policy": state.config.corpus_policy.model_copy(
                        update={"max_characters": 101}
                    )
                }
            ),
        ),
    )
    rejection(
        "project.config.usage_limit",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(update={"usage_limits": ResourceUsagePolicy()}),
        ),
    )
    rejection(
        "project.config.usage_limit",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(
                update={
                    "usage_limits": ResourceUsagePolicy(
                        project=UsagePolicy(
                            max_calls=10,
                            max_estimated_tokens=100,
                            max_output_tokens=None,
                        )
                    )
                }
            ),
        ),
    )
    imports = installed.corpus_imports.model_copy(
        update={
            "limits": installed.corpus_imports.limits.model_copy(
                update={"max_records": 501}
            )
        }
    )
    rejection(
        "project.config.import_limit",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(update={"corpus_imports": imports}),
        ),
    )


def test_endpoint_choice_must_equal_installation_or_be_disabled():
    endpoint = StoreCheckConfig(
        url="https://store.example/check", profile="default", bearer_token_env="TOKEN"
    )
    installed = ProjectConfig(store_check=endpoint)
    state = initial(installed)
    update_configuration(
        state, installed, ADMIN, state.config.model_copy(update={"store_check": None})
    )
    changed = endpoint.model_copy(update={"bearer_token_env": "OTHER_TOKEN"})
    rejection(
        "project.config.endpoint",
        lambda: update_configuration(
            state,
            installed,
            ADMIN,
            state.config.model_copy(update={"store_check": changed}),
        ),
    )


def test_revision_hash_ignores_only_own_hash():
    provisional = ProjectRevision.model_construct(
        project_id="rg",
        revision=1,
        state=initial(),
        sha256="0" * 64,
        operation_id="op",
        request_sha256="1" * 64,
        actor_id="root",
        reason="Bootstrap",
        created_at=datetime.now(UTC),
    )
    revision = ProjectRevision.model_validate(
        provisional.model_copy(
            update={"sha256": revision_sha256(provisional)}
        ).model_dump()
    )
    assert revision_sha256(revision) == revision_sha256(
        revision.model_copy(update={"sha256": "f" * 64})
    )
    assert revision_sha256(revision) != revision_sha256(
        revision.model_copy(update={"reason": "Other reason"})
    )
