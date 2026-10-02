"""Billing identities require authoritative scope without inventing a billing party."""

import pytest

from datamodel_workflow.connections.usage_policy import (
    build_resource_scopes,
    select_usage_charge_scopes,
)
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.usage import ResourceUsagePolicy, UsageContext, UsagePolicy


@pytest.mark.parametrize(
    "connection,mode,personal",
    [
        ("personal", "api", True),
        ("installation", "api", False),
        ("device", "local", False),
    ],
)
def test_charge_targets_preserve_personal_route_and_all_context_scopes(
    connection, mode, personal
):
    context = UsageContext(project_id="project", thread_id="thread", batch_id="batch")
    assert select_usage_charge_scopes(
        "owner", connection, mode, context, ResourceUsagePolicy()
    ) == (personal, build_resource_scopes("owner", context))
    if personal:
        assert select_usage_charge_scopes(
            "owner", connection, mode, None, ResourceUsagePolicy()
        ) == (True, ())
    else:
        with pytest.raises(IntegrityViolation) as failure:
            select_usage_charge_scopes(
                "owner", connection, mode, None, ResourceUsagePolicy()
            )
        assert failure.value.code == "integrity_violation"
        assert str(failure.value) == "resource_usage_scope_unavailable"


@pytest.mark.parametrize("kind", ["project", "thread", "batch"])
def test_configured_allowance_requires_context_and_batch_identity(kind):
    allowance = UsagePolicy(max_calls=1, max_estimated_tokens=10, max_output_tokens=1)
    policy = ResourceUsagePolicy(**{kind: allowance})
    with pytest.raises(IntegrityViolation) as failure:
        select_usage_charge_scopes("owner", "personal", "api", None, policy)
    assert failure.value.code == "integrity_violation"
    assert str(failure.value) == "resource_usage_scope_unavailable"
    context = UsageContext(project_id="project", thread_id="child", batch_work=True)
    if kind == "batch":
        with pytest.raises(IntegrityViolation) as failure:
            select_usage_charge_scopes("owner", "personal", "api", context, policy)
        assert failure.value.code == "integrity_violation"
        assert str(failure.value) == "batch_usage_scope_unavailable"
    else:
        assert select_usage_charge_scopes(
            "owner", "personal", "api", context, policy
        ) == (
            True,
            build_resource_scopes("owner", context),
        )
