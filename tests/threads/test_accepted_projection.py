"""Accepted examples expose their declared content and provenance only."""

import pytest

from datamodel_workflow.threads.acceptance.projection import accepted_projection


@pytest.mark.parametrize("task", ["annotation", "datamodel"])
def test_new_internal_fields_are_private_and_public_values_are_detached(task):
    stored = {
        "revision": 2,
        "internal_note": "private acceptance detail",
        "content": {
            "draft": {"annotations": ["Person"]},
            "explanation": "source-led example",
            "internal_note": "private generation detail",
        },
        "annotation_links": ["annotation-a"],
        "ontology_links": ["ontology-a"],
        "provenance": {
            "thread_id": "thread-a",
            "snapshot": {"closure_sha256": "a" * 64},
            "internal_note": "private workflow detail",
        },
    }
    public = accepted_projection(stored, task)
    assert public is not None
    assert "internal_note" not in public
    assert "internal_note" not in public["content"]
    assert "internal_note" not in public["provenance"]
    assert public["revision"] == 2
    assert public["provenance"]["thread_id"] == "thread-a"
    public["provenance"]["snapshot"]["closure_sha256"] = "b" * 64
    assert stored["provenance"]["snapshot"]["closure_sha256"] == "a" * 64
    if task == "annotation":
        assert public["content"] == {"draft": {"annotations": ["Person"]}}
        public["annotation_links"].append("local-edit")
        assert stored["annotation_links"] == ["annotation-a"]
        assert public["ontology_links"] == ["ontology-a"]
    else:
        assert public["content"] == {"explanation": "source-led example"}
        assert "annotation_links" not in public
