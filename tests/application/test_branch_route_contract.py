from __future__ import annotations

from datamodel_workflow.datamodel.sources.versions import build_scoped_tag_name


def test_annotations_and_ontologies_share_branch_scoped_tag_format():
    assert build_scoped_tag_name("analysis", "0.1.0") == "analysis_v0.1.0"
