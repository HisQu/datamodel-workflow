"""A typed-segment selector visits nested matches once, in document order."""

import pytest

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.content.public.process import SubjectTextSelector
from dmw.kernel.refs import SegmentPath, VersionRef
from dmw.threads.preparation.selector_reads import Subject
from dmw.threads.preparation.selector_values import _text_units
from tests.threads.log_builder import OUTLINE


@pytest.mark.parametrize("scope", ["", "group.1", "group.1/unit.1"])
def test_nested_typed_segments_are_unique_for_document_and_segment_scopes(scope: str) -> None:
    text = "Fictional outer and inner text."
    inner = Segment("unit", 1, 10, 20, ())
    outer = Segment("unit", 1, 0, len(text), (inner,))
    group = Segment("group", 1, 0, len(text), (outer,))
    root = Segment("document", None, 0, len(text), (group,))
    reference: VersionRef = OUTLINE.steps[0].step
    document = CorpusDocument(reference.item_id, "fictional", {}, text, root)
    path = SegmentPath.parse(scope).steps if scope else ()
    segment = {"": root, "group.1": group, "group.1/unit.1": outer}[scope]
    subject = Subject(
        reference=f"{reference}#{scope}" if scope else str(reference),
        document_reference=reference,
        document=document,
        segment=segment,
        path=path,
    )
    selector = SubjectTextSelector.model_validate(
        {
            "kind": "subject_text",
            "version": 1,
            "scope": {"segment_type": "unit"},
            "render": "plain",
        }
    )
    rendered = _text_units(selector, subject)
    assert isinstance(rendered.value, list)
    expected = [f"{reference}#group.1/unit.1", f"{reference}#group.1/unit.1/unit.1"]
    assert [unit["unit"] for unit in rendered.value if isinstance(unit, dict)] == expected
    assert [unit["text"] for unit in rendered.value if isinstance(unit, dict)] == [
        text,
        text[10:20],
    ]
