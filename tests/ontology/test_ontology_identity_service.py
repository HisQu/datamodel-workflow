from __future__ import annotations

from types import SimpleNamespace

import pytest
from unittest.mock import Mock

from datamodel_workflow.runtime import ontology_identity
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.ontology.ontology_references import OntologyVersionIdentity


@pytest.mark.asyncio
async def test_resolve_tag_ontology_identity_rejects_empty_ttl(monkeypatch):
    branch_context = SimpleNamespace(
        branch_slug="feature_foo",
        github_branch="feature/foo",
    )
    fetched = Mock(return_value=("   ", "a" * 40, "b" * 40))
    monkeypatch.setattr(ontology_identity, "read_github_file_at_ref", fetched)

    with pytest.raises(ResourceNotFound):
        await ontology_identity.resolve_tag_ontology_identity(
            ontology_version="1.2.3",
            branch_context=branch_context,
        )
    assert fetched.call_count == 1
    assert fetched.call_args.kwargs["ref_name"] == "feature_foo_v1.2.3"
    assert not fetched.return_value[0].strip()


@pytest.mark.asyncio
async def test_resolve_tag_ontology_identity_builds_scoped_ref(monkeypatch):
    branch_context = SimpleNamespace(
        branch_slug="feature_foo",
        github_branch="feature/foo",
    )
    monkeypatch.setattr(
        ontology_identity,
        "read_github_file_at_ref",
        lambda *args, **kwargs: ("TTL", "a" * 40, "b" * 40),
    )

    identity = await ontology_identity.resolve_tag_ontology_identity(
        ontology_version="1.2.3",
        branch_context=branch_context,
    )

    assert identity.branch_slug == "feature_foo"
    assert identity.version == "1.2.3"
    assert identity.ttl_content == "TTL"
    assert identity.ref.ref_name == "feature_foo_v1.2.3"
    assert identity.ref.base_ref_name == "feature/foo"
    assert identity.ref.commit_sha == "a" * 40


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes,code",
    [
        ({"ontology_identity": None}, "ontology.identity.selection_required"),
        ({"branch": "other"}, "ontology.identity.branch_conflict"),
        (
            {
                "branch_context": SimpleNamespace(
                    branch_slug="other", github_branch="other"
                )
            },
            "ontology.identity.context_conflict",
        ),
    ],
)
async def test_identity_guards_identify_conflict_before_source_read(
    monkeypatch, changes, code
):
    fetched = Mock(return_value=("TTL", "a" * 40, "b" * 40))
    monkeypatch.setattr(ontology_identity, "read_github_file_at_ref", fetched)
    baseline = {
        "ontology_identity": OntologyVersionIdentity(branch="main", version="1.2.3"),
        "branch_context": SimpleNamespace(branch_slug="main", github_branch="main"),
    }
    assert (
        await ontology_identity.resolve_tag_ontology_identity(**baseline)
    ).version == "1.2.3"
    fetched.reset_mock()
    with pytest.raises(InvalidRequest) as failure:
        await ontology_identity.resolve_tag_ontology_identity(**{**baseline, **changes})
    assert failure.value.code == code
    fetched.assert_not_called()
