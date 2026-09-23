from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.datamodel_workflow.services import ontology_identity


@pytest.mark.asyncio
async def test_resolve_tag_ontology_identity_rejects_empty_ttl(monkeypatch):
    branch_context = SimpleNamespace(
        branch_slug="feature_foo",
        github_branch="feature/foo",
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_file_from_ref",
        lambda *args, **kwargs: ("   ", "a" * 40, "b" * 40),
    )

    with pytest.raises(ValueError, match="Resolved ontology content is empty"):
        await ontology_identity.resolve_tag_ontology_identity(
            ontology_version="1.2.3",
            branch_context=branch_context,
        )


@pytest.mark.asyncio
async def test_resolve_tag_ontology_identity_builds_scoped_ref(monkeypatch):
    branch_context = SimpleNamespace(
        branch_slug="feature_foo",
        github_branch="feature/foo",
    )
    monkeypatch.setattr(
        ontology_identity,
        "_get_file_from_ref",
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
