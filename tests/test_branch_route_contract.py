from __future__ import annotations

from src.datamodel_workflow.github_io import build_scoped_tag_name


def test_ner_guideline_versions_use_branch_scoped_tags():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"


def test_ontology_context_versions_use_branch_scoped_tags():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"
