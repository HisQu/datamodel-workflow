from __future__ import annotations

from types import SimpleNamespace

import pytest
from unittest.mock import Mock

from datamodel_workflow.runtime import ontology_identity
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.ontology.ontology_references import OntologyVersionIdentity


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
def test_identity_guards_reject_conflicting_selection(changes, code):
    baseline = {
        "ontology_identity": OntologyVersionIdentity(branch="main", version="1.2.3"),
        "branch_context": SimpleNamespace(branch_slug="main", github_branch="main"),
    }
    assert (
        ontology_identity.coalesce_ontology_version_identity(**baseline).version
        == "1.2.3"
    )
    with pytest.raises(InvalidRequest) as failure:
        ontology_identity.coalesce_ontology_version_identity(**{**baseline, **changes})
    assert failure.value.code == code


@pytest.mark.asyncio
@pytest.mark.parametrize("version", ["1.2.3", "v1.2.3", "feature_foo_v1.2.3"])
async def test_retained_viewer_and_release_reads_coalesce_loose_identity(
    monkeypatch, version
):
    """Retained adapters use the shared identity before source reads."""
    from unittest.mock import AsyncMock
    from datamodel_workflow.routes import ontology_reads
    from datamodel_workflow.runtime import ontology_source

    context = SimpleNamespace(branch_slug="feature_foo", github_branch="feature/foo")
    monkeypatch.setattr(
        ontology_reads.branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=context),
    )
    viewer_identity = Mock(wraps=ontology_identity.coalesce_ontology_version_identity)
    release_identity = Mock(wraps=ontology_identity.coalesce_ontology_version_identity)
    monkeypatch.setattr(
        ontology_reads, "coalesce_ontology_version_identity", viewer_identity
    )
    monkeypatch.setattr(
        ontology_source, "coalesce_ontology_version_identity", release_identity
    )
    fetched = Mock(
        return_value=(
            "@prefix owl: <http://www.w3.org/2002/07/owl#> . <https://example.org/C> a owl:Class .",
            "a" * 40,
            "b" * 40,
        )
    )
    monkeypatch.setattr(ontology_source, "read_github_file_at_ref", fetched)

    response = await ontology_reads._build_ontology_viewer_response(
        tag=version, branch="feature_foo"
    )
    assert response["version"] == "feature_foo_v1.2.3"
    assert response["ontology_ref"]["ref_name"] == "feature_foo_v1.2.3"
    assert {file["commit_sha"] for file in response["files"]} == {"a" * 40}
    viewer_identity.assert_called_once_with(
        ontology_version=version, branch_context=context
    )
    release_identity.assert_called_once_with(
        ontology_version="1.2.3", branch="feature_foo"
    )
    assert fetched.call_args_list[0].kwargs == {
        "ref_type": "tag",
        "ref_name": "feature_foo_v1.2.3",
    }
    assert all(
        call.kwargs == {"ref_type": "commit", "ref_name": "a" * 40}
        for call in fetched.call_args_list[1:]
    )
