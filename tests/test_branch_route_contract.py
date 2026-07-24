from __future__ import annotations

from src.datamodel_workflow.branch_storage import BranchContext
from src.datamodel_workflow.github_io import build_scoped_tag_name
from src.datamodel_workflow.routes.ner import _guideline_ref_name


def test_ner_guideline_versions_use_branch_scoped_tags():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"


def test_ner_guideline_ref_uses_registered_github_branch() -> None:
    context = BranchContext(
        branch_slug="isolated_experiment",
        github_branch="shared_assets",
        annotation_collection="annotations__isolated_experiment",
        ontology_collection="ontologies__isolated_experiment",
    )

    assert _guideline_ref_name(context, "0.1.0") == ("shared_assets_v0.1.0")


def test_ontology_context_versions_use_branch_scoped_tags():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"
