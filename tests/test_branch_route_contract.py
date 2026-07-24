from __future__ import annotations

from src.datamodel_workflow.branch_storage import BranchContext
from src.datamodel_workflow.github_io import build_scoped_tag_name
from src.datamodel_workflow.routes.ner import _guideline_ref_name
from src.datamodel_workflow.services.ontology_identity import (
    build_tag_ontology_ref,
)


def test_ner_guideline_versions_use_branch_scoped_tags():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"


def test_ner_guideline_ref_uses_registered_github_branch() -> None:
    context = BranchContext(
        branch_slug="isolated_experiment",
        github_branch="shared_assets",
        annotation_collection="annotations__isolated_experiment",
        ontology_collection="ontologies__isolated_experiment",
        github_tag_scope="shared_assets",
    )

    assert _guideline_ref_name(context, "0.1.0") == ("shared_assets_v0.1.0")


def test_ontology_ref_uses_registered_asset_tag_scope() -> None:
    context = BranchContext(
        branch_slug="isolated_experiment",
        github_branch="feature/assets",
        annotation_collection="annotations__isolated_experiment",
        ontology_collection="ontologies__isolated_experiment",
        github_tag_scope="shared_assets",
    )

    ontology_ref = build_tag_ontology_ref(context, "0.1.0", "TTL")

    assert ontology_ref.ref_name == "shared_assets_v0.1.0"
    assert ontology_ref.base_ref_name == "feature/assets"


def test_ontology_ref_defaults_to_database_branch_tag_scope() -> None:
    context = BranchContext(
        branch_slug="feature_foo",
        github_branch="feature/foo",
        annotation_collection="annotations__feature_foo",
        ontology_collection="ontologies__feature_foo",
    )

    ontology_ref = build_tag_ontology_ref(context, "0.1.0", "TTL")

    assert ontology_ref.ref_name == "feature_foo_v0.1.0"
    assert ontology_ref.base_ref_name == "feature/foo"


def test_ontology_context_versions_use_branch_scoped_tags():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"
