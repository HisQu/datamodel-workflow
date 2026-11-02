"""`builtin:check_annotations@1`, step 3 of Annotation mode (workflow-design-proposal.md 0.4,
0.8 O2): an annotation set is checked by the one validator agent submissions and a person's
edits already pass (W-6). A span whose quote is not at its offsets, a label the label list
lacks and an exact duplicate (same span, same label) fail; overlapping spans pass, as in v1
(`legacy/pipelines/NER/src/ner/scripts/llm_and_validation.py:77`). Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.corpus import CorpusDocument, Segment
from dmw.content.public.process import ModelUse, ValueKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import (
    BUILTIN_TOOLS,
    CHECK_ANNOTATIONS,
    CHECK_REPORT_OUTPUT,
    CHECKED_ANNOTATIONS_INPUT,
)
from dmw.threads.services.tool_turns.annotation_check_tool import annotation_check_report

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule

TEXT: Final = "Konrad dux. Monten.\nKonrad de ante diem."
"""A fictional regest: a head, then one subentry."""
DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
LABELS: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("c" * 40))


def _content() -> ContentModule:
    head = Segment("head", None, 0, TEXT.index("\n"), ())
    subentry = Segment("subentry", 1, TEXT.index("\n") + 1, len(TEXT), ())
    root = Segment("regest", None, 0, len(TEXT), (head, subentry))
    document = CorpusDocument(DOCUMENT.item_id, "10300115", {}, TEXT, root)

    async def open_document(reference: VersionRef) -> SimpleNamespace:
        assert reference == DOCUMENT
        return SimpleNamespace(reference=reference, document=document)

    async def open_label_list(reference: VersionRef) -> SimpleNamespace:
        assert reference == LABELS
        return SimpleNamespace(label_keys=lambda: frozenset({"person", "place"}))

    return cast(
        "ContentModule",
        SimpleNamespace(
            corpora=SimpleNamespace(open_document=open_document),
            process_items=SimpleNamespace(open_label_list=open_label_list),
        ),
    )


def _mark(quote: str, label: str, *, segment: str = "head", start: int | None = None) -> JsonValue:
    offset = TEXT.index(quote) if start is None else start
    return {
        "segment": f"{DOCUMENT}#{segment}",
        "start": offset,
        "end": offset + len(quote),
        "quote": quote,
        "label": label,
        "note": "",
    }


def _set(*marks: JsonValue) -> JsonValue:
    """An annotation set as the annotate step's output reaches a tool input."""
    return {"document": str(DOCUMENT), "label_list": str(LABELS), "annotations": list(marks)}


async def _report(*marks: JsonValue) -> dict[str, JsonValue]:
    report = await annotation_check_report(_content(), _set(*marks))
    assert isinstance(report, dict)
    return report


def _messages(report: dict[str, JsonValue]) -> list[str]:
    results = report["results"]
    assert isinstance(results, list)
    assert len(results) == 1
    result = results[0]
    assert isinstance(result, dict)
    findings = result["findings"]
    assert isinstance(findings, list)
    assert result["finding_count"] == len(findings)
    assert result["status"] == report["status"]
    return [str(finding["message"]) for finding in findings if isinstance(finding, dict)]


def test_the_catalogue_offers_the_check_to_steps() -> None:
    """Spec: 0.4 step 3, a tool over the existing validators: the annotation set in, a check
    report out, no LLM."""
    interface = BUILTIN_TOOLS[CHECK_ANNOTATIONS]

    assert str(CHECK_ANNOTATIONS) == "builtin:check_annotations@1"
    assert set(interface.inputs) == {CHECKED_ANNOTATIONS_INPUT}
    checked = interface.inputs[CHECKED_ANNOTATIONS_INPUT]
    assert checked.accepts == (ValueKind.ANNOTATIONS,)
    assert checked.required
    assert dict(interface.outputs) == {CHECK_REPORT_OUTPUT: ValueKind.CHECK_REPORT}
    assert CHECK_REPORT_OUTPUT == "report"
    assert interface.model_use is ModelUse.NONE


@pytest.mark.asyncio
async def test_a_set_whose_spans_and_labels_fit_passes() -> None:
    report = await _report(_mark("Konrad", "person"), _mark("Monten", "place"))

    assert report["status"] == "pass"
    assert _messages(report) == []
    assert report["annotation_count"] == 2


@pytest.mark.asyncio
async def test_a_span_whose_quote_is_not_at_its_offsets_fails() -> None:
    """Spec: WI-4 "make sure that text actually exists that is annotated" (WI-6.4)."""
    report = await _report(_mark("Konrad", "person"), _mark("Monten", "place", start=13))

    assert report["status"] == "fail"
    [message] = _messages(report)
    assert '[head] "Monten" → place' in message
    assert "offsets" in message


@pytest.mark.asyncio
async def test_a_label_the_label_list_lacks_fails() -> None:
    report = await _report(_mark("Konrad", "office"))

    assert report["status"] == "fail"
    [message] = _messages(report)
    assert '[head] "Konrad" → office' in message
    assert "'office' is no label of the label list" in message


@pytest.mark.asyncio
async def test_overlapping_spans_pass_and_an_exact_duplicate_fails() -> None:
    """Spec: 0.8 O2, built provisionally to the recommendation: overlaps are allowed as v1
    allowed them; only the same span with the same label twice is refused."""
    overlapping = await _report(
        _mark("Konrad dux.", "person"),
        _mark("dux. Monten", "place"),
        _mark("Monten", "place"),
        _mark("Monten", "person"),
    )
    assert overlapping["status"] == "pass"
    assert _messages(overlapping) == []

    duplicated = await _report(_mark("Konrad", "person"), _mark("Konrad", "person"))
    assert duplicated["status"] == "fail"
    [message] = _messages(duplicated)
    assert "same span already has this label" in message
