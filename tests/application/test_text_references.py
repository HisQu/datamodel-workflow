from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.text_references import (
    DocumentRef,
    SegmentRef,
    convert_text_span,
    document_reference,
    require_document_text,
    segment_reference,
    segment_span,
    segment_text,
)


def reference(text: str, project: str = "rg") -> DocumentRef:
    return document_reference(
        project_id=project,
        corpus_id="records",
        document_id="42",
        revision="source-1",
        text=text,
    )


def test_exact_text_document_identity_is_scoped_and_immutable() -> None:
    text = "A\U0001f600e\u0301\r\nA"
    first = reference(text)
    second = reference(text, project="other")

    assert first.text_sha256 == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert first != second
    assert len({first, second}) == 2
    assert DocumentRef.model_validate_json(first.model_dump_json()) == first
    with pytest.raises(ValidationError) as rejected:
        first.project_id = "other"
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("frozen_instance", ("project_id",))
    ]


@pytest.mark.parametrize(
    "changed",
    ["A\U0001f600\u00e9\r\nA", "A\U0001f600e\u0301\nA", "A\U0001f600e\u0301\r\nA "],
)
def test_text_revisions_are_not_silently_normalized(changed: str) -> None:
    source = reference("A\U0001f600e\u0301\r\nA")
    frozen = source.model_dump_json()
    assert hashlib.sha256(changed.encode("utf-8")).hexdigest() != source.text_sha256
    with pytest.raises(ValueError):
        require_document_text(source, changed)
    assert source.model_dump_json() == frozen


def test_repeated_text_has_distinct_stable_segment_addresses() -> None:
    text = "Rome met Rome"
    document = reference(text)
    first = segment_reference(
        document=document, segment_id="first-place", text=text, start=0, end=4
    )
    last = segment_reference(
        document=document, segment_id="second-place", text=text, start=9, end=13
    )
    assert segment_text(first, text) == segment_text(last, text) == "Rome"
    assert first != last
    assert len({first, last}) == 2
    assert SegmentRef.model_validate_json(last.model_dump_json()) == last
    with pytest.raises(ValidationError) as rejected:
        last.start = 0
    assert [(e["type"], e["loc"]) for e in rejected.value.errors()] == [
        ("frozen_instance", ("start",))
    ]


def test_browser_span_preserves_emoji_combining_mark_and_crlf_positions() -> None:
    text = "A\U0001f600e\u0301\r\nZ"
    segment = segment_reference(
        document=reference(text),
        segment_id="selection",
        text=text,
        start=1,
        end=7,
        offset_unit="utf16",
    )
    assert (segment.start, segment.end) == (1, 6)
    assert segment_text(segment, text) == "\U0001f600e\u0301\r\n"
    assert segment_span(segment, text, offset_unit="utf16") == (1, 7)
    # Combining marks are independently addressable code points, not graphemes.
    assert convert_text_span(text, 3, 4, from_unit="codepoint", to_unit="utf16") == (
        4,
        5,
    )


def test_every_nonempty_unicode_span_round_trips_at_browser_boundary() -> None:
    text = "\U0001f600a\u0301\r\n\U0001f680"
    for start in range(len(text)):
        for end in range(start + 1, len(text) + 1):
            expected = (
                len(text[:start].encode("utf-16-le")) // 2,
                len(text[:end].encode("utf-16-le")) // 2,
            )
            actual = convert_text_span(
                text, start, end, from_unit="codepoint", to_unit="utf16"
            )
            assert actual == expected
            assert convert_text_span(
                text, *actual, from_unit="utf16", to_unit="codepoint"
            ) == (start, end)


@pytest.mark.parametrize("start,end", [(1, 2), (2, 3), (2, 4)])
def test_surrogate_pair_splits_are_rejected(start: int, end: int) -> None:
    assert 2 in (start, end)  # The second UTF-16 unit lies inside the emoji.
    for target in ("codepoint", "utf16"):
        with pytest.raises(ValueError):
            convert_text_span(
                "a\U0001f600z", start, end, from_unit="utf16", to_unit=target
            )


@pytest.mark.parametrize(
    "start,end", [(-1, 1), (1, 1), (2, 1), (0, 4), (False, 1), (0, True)]
)
def test_invalid_core_spans_are_rejected(start: int, end: int) -> None:
    text = "abc"
    with pytest.raises(ValueError):
        segment_reference(
            document=reference(text),
            segment_id="invalid",
            text=text,
            start=start,
            end=end,
        )


def test_empty_document_is_valid_but_has_no_nonempty_segment() -> None:
    document = reference("")
    require_document_text(document, "")
    for end in (0, 1):
        with pytest.raises(ValueError):
            segment_reference(
                document=document, segment_id="invalid", text="", start=0, end=end
            )


def test_segment_use_checks_deserialized_bounds_and_stale_text() -> None:
    document = reference("Rome")
    outside = SegmentRef(document=document, segment_id="bad", start=0, end=20)
    assert outside.end > len("Rome")
    with pytest.raises(ValueError):
        segment_text(outside, "Rome")
    valid = SegmentRef(document=document, segment_id="place", start=0, end=4)
    frozen = valid.model_dump_json()
    assert hashlib.sha256(b"Romo").hexdigest() != document.text_sha256
    with pytest.raises(ValueError):
        segment_span(valid, "Romo", offset_unit="utf16")
    assert valid.model_dump_json() == frozen
    assert segment_text(valid, "Rome") == "Rome"


@pytest.mark.parametrize(
    "field,value", [("project_id", "  "), ("text_sha256", "ABC"), ("revision", 1)]
)
def test_reference_contract_rejects_incomplete_identity(
    field: str, value: object
) -> None:
    payload = reference("Rome").model_dump()
    payload[field] = value
    with pytest.raises(ValidationError):
        DocumentRef.model_validate(payload)


def test_non_utf8_surrogate_text_is_rejected() -> None:
    with pytest.raises(ValueError):
        reference("broken\ud800")
