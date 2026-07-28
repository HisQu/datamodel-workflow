from __future__ import annotations

import pytest

from src.datamodel_workflow.branch_storage import BranchContext
from src.datamodel_workflow.services import ontology_identity


@pytest.mark.asyncio
async def test_resolve_tag_ontology_identity_rejects_empty_ttl(monkeypatch):
    branch_context = BranchContext(
        branch_slug="feature_foo",
        github_branch="feature/foo",
        annotation_collection="annotations_feature_foo",
        ontology_collection="ontologies_feature_foo",
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_processed_ontology_content",
        lambda version, *, branch_slug: "   ",
    )

    with pytest.raises(ValueError, match="Resolved ontology content is empty"):
        await ontology_identity.resolve_tag_ontology_identity(
            ontology_version="1.2.3",
            branch_context=branch_context,
        )


@pytest.mark.asyncio
async def test_resolve_tag_ontology_identity_builds_scoped_ref(monkeypatch):
    branch_context = BranchContext(
        branch_slug="feature_foo",
        github_branch="feature/foo",
        annotation_collection="annotations_feature_foo",
        ontology_collection="ontologies_feature_foo",
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_processed_ontology_content",
        lambda version, *, branch_slug: "TTL",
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
