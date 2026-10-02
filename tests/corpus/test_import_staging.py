"""Import revision decisions use exact sections and observed source ownership."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.corpus.heads import SourceHead, GenerationMember
from datamodel_workflow.corpus.imports.inputs import ParsedRecord
from datamodel_workflow.corpus.imports.staging import (
    ImportRevisionContext,
    import_base_revision,
    plan_import_record,
)
from datamodel_workflow.corpus.models import CorpusScope, SourceRevision

CONTEXT = ImportRevisionContext(CorpusScope("project", "corpus"), "source", "a" * 64)


def record(sections=("Alice",), metadata=None):
    return ParsedRecord(
        "doc", sections, metadata or {}, "row 1", utf8_sha256("\n".join(sections))
    )


def revision(identity, sections=("Alice",)):
    document = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="doc",
        revision=identity,
        text="\n".join(sections),
    )
    return SourceRevision(
        document, sections, None, "owner", "Reason", datetime(2026, 1, 1, tzinfo=UTC)
    )


def plan(
    incoming,
    *,
    context=CONTEXT,
    head=None,
    member=None,
    current=None,
    base_revision=None,
    base=None,
):
    return plan_import_record(
        incoming,
        context,
        head=head,
        member=member,
        current=current,
        base_revision=base_revision,
        base=base,
    )


@pytest.mark.parametrize(
    "member, head, expected",
    [
        (
            GenerationMember("member", "original", "source", False),
            SourceHead("edit", "original", 2, "source", "head-base"),
            "member",
        ),
        (
            GenerationMember("member", "original", "source", True),
            SourceHead("edit", "original", 2, "source", "head-base"),
            "head-base",
        ),
        (
            GenerationMember("member", "original", "foreign", False),
            SourceHead("edit", "original", 2, "source", "head-base"),
            "head-base",
        ),
        (None, SourceHead("original", "original", 1), None),
        (GenerationMember("member", "original", "source", True), None, None),
    ],
)
def test_import_base_obeys_present_source_membership_then_upstream_head(
    member, head, expected
):
    assert import_base_revision("source", head, member) == expected


def test_unchanged_upstream_sections_reuse_base_before_identical_original_adoption():
    staged, candidate = plan(
        record(),
        head=SourceHead("original", "original", 1),
        current=revision("original"),
        base_revision="upstream",
        base=revision("upstream"),
    )
    assert staged.revision == staged.base_revision == "upstream"
    assert staged.expected_current_revision == "original"
    assert candidate is None


def test_metadata_and_recipe_refresh_preserve_exact_text_revision():
    base = revision("upstream")
    first, first_candidate = plan(
        record(metadata={"title": "old"}), base_revision="upstream", base=base
    )
    second, second_candidate = plan(
        record(metadata={"title": "new"}),
        context=replace(CONTEXT, recipe_sha256="b" * 64),
        base_revision="upstream",
        base=base,
    )
    assert first.revision == second.revision == "upstream"
    assert first_candidate is second_candidate is None
    assert second.record.metadata == {"title": "new"}


def test_identical_unowned_original_is_adopted_without_new_candidate():
    staged, candidate = plan(
        record(),
        head=SourceHead("original", "original", 1),
        current=revision("original"),
    )
    assert staged.revision == staged.expected_current_revision == "original"
    assert staged.base_revision is staged.expected_source_key is None
    assert candidate is None


@pytest.mark.parametrize(
    "head",
    [
        SourceHead("original", "original", 1, "foreign", "original"),
        SourceHead("edit", "original", 2),
    ],
)
def test_foreign_or_manually_edited_original_does_not_get_adopted(head):
    staged, candidate = plan(
        record(), head=head, current=revision(head.current_revision)
    )
    assert staged.revision.startswith("import-")
    assert staged.expected_current_revision == head.current_revision
    assert staged.expected_source_key == head.upstream_source_key
    assert candidate is not None
    assert candidate.parent is None


def test_equal_joined_bytes_with_different_sections_make_distinct_revision():
    incoming = record(("Alice\nSmith",))
    base = revision("upstream", ("Alice", "Smith"))
    assert incoming.text_sha256 == base.document.text_sha256
    staged, candidate = plan(
        incoming, base_revision="upstream", base=base, current=base
    )
    assert staged.revision != "upstream"
    assert candidate.parent == base.document
    assert candidate.sections == incoming.sections


def test_changed_upstream_keeps_manual_revision_as_review_fence():
    base = revision("upstream")
    current = revision("edit", ("Alice corrected",))
    member = GenerationMember("upstream", "original", "source", False)
    staged, candidate = plan(
        record(("Alice refreshed",)),
        head=SourceHead("edit", "original", 2, "source", "upstream"),
        member=member,
        current=current,
        base_revision="upstream",
        base=base,
    )
    assert staged.expected_current_revision == "edit"
    assert staged.expected_source_key == "source"
    assert staged.base_revision == "upstream"
    assert candidate.parent == base.document
    assert candidate.author_id == "import" and candidate.origin == "import"


def test_removed_member_still_fences_source_ownership_without_supplying_base():
    staged, candidate = plan(
        record(), member=GenerationMember("old", "original", "foreign", True)
    )
    assert staged.expected_source_key == "foreign"
    assert staged.expected_current_revision is staged.base_revision is None
    assert candidate is not None
