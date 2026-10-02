"""Corpus precedence and publication policy without a storage adapter."""

import pytest

from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.corpus.heads import (
    GenerationMember,
    SourceHead,
    effective_revision,
    manual_publication,
    source_view_revisions,
)
from datamodel_workflow.runtime.corpus.head_state import (
    generation_member,
    publication_fields,
    source_head,
)


@pytest.mark.parametrize(
    "head,member,expected",
    [
        (None, None, None),
        (SourceHead("edit", "original", 2), None, "edit"),
        (None, GenerationMember("new", "original", "source", False), "new"),
        (
            SourceHead("edit", "original", 2, "source", "old"),
            GenerationMember("new", "original", "source", False),
            "edit",
        ),
        (
            SourceHead("old", "original", 1, "source", "old"),
            GenerationMember("new", "original", "source", False),
            "new",
        ),
        (
            SourceHead("original", "original", 1),
            GenerationMember("new", "original", "source", False),
            "new",
        ),
        (
            SourceHead("original", "original", 1),
            GenerationMember("new", "other-original", "source", False),
            "original",
        ),
        (
            SourceHead("edit", "original", 2, "other-source", "old"),
            GenerationMember("new", "original", "source", False),
            "new",
        ),
        (
            SourceHead("edit", "original", 2),
            GenerationMember("old", "original", "source", True),
            None,
        ),
    ],
)
def test_effective_revision_precedence(head, member, expected):
    assert effective_revision(head, member) == expected


def test_view_keeps_first_original_and_exact_selected_revision():
    head = SourceHead("edit", "original", 2, "source", "old")
    member = GenerationMember("new", "import-original", "source", False)
    assert source_view_revisions(head, member, "historical") == (
        "edit",
        "original",
        "historical",
    )
    assert source_view_revisions(None, member, None) == (
        "new",
        "import-original",
        "new",
    )
    with pytest.raises(ResourceNotFound):
        source_view_revisions(
            head, GenerationMember("old", "original", "source", True), "historical"
        )


def test_manual_publication_preserves_original_and_omits_absent_upstream_writes():
    member = GenerationMember("upstream", "original", "source", False)
    first = manual_publication("edit", "upstream", None, member, 7)
    assert (first.original_revision, first.sequence, first.visibility_version) == (
        "original",
        1,
        8,
    )
    assert first.upstream == ("source", "upstream")
    row = publication_fields(first)
    assert (row["pending_revision"], row["pending_parent"]) == ("edit", "upstream")
    head = SourceHead("edit", "original", 1, "source", "upstream")
    next_plan = manual_publication("edit-2", "edit", head, None, 8)
    assert (
        next_plan.original_revision,
        next_plan.sequence,
        next_plan.visibility_version,
    ) == ("original", 2, 9)
    updated = {**row, **publication_fields(next_plan)}
    assert updated["upstream_source_key"] == "source"
    assert updated["upstream_revision"] == "upstream"
    assert "upstream_source_key" not in publication_fields(next_plan)
    assert "upstream_revision" not in publication_fields(next_plan)


def test_adapter_projects_absent_optional_fields_and_rejects_invalid_state():
    row = {
        "current_revision": "original",
        "original_revision": "original",
        "sequence": 1,
    }
    assert source_head(row) == SourceHead("original", "original", 1)
    assert source_head(None) is None and generation_member(None) is None
    with pytest.raises(IntegrityViolation):
        source_head({**row, "upstream_revision": 17})
    with pytest.raises(IntegrityViolation):
        source_head({**row, "sequence": True})
