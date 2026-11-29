"""Spec: run-view-polish (the image review of 28 Nov and its Sol review r1): a request's details say
a part was shortened only where its text was, and the references a selection names its entries by
are no text the step's budget measures. Pure, with fictional texts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import CompactionMethod
from dmw.threads.preparation.compaction import FIT_TO_BUDGET, compact

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

TERMS = ("", "", "")
"""A terms part whose selector matched nothing: empty at every level."""
LABELS = ("people: persons named; places: towns named. " * 4, "people; places.")
REFERENCE = "Document: 0f0e@abc123\n"


def _fit(budget: int, order: list[str]) -> CompactionMethod:
    return CompactionMethod.model_validate(
        {
            "method": FIT_TO_BUDGET,
            "version": 1,
            "parameters": {"maximum_input_tokens": budget, "reduce_in_order": order},
        }
    )


def _render(
    parts: Mapping[str, tuple[str, ...]], prefix: str = ""
) -> Callable[[Mapping[str, int]], str]:
    return lambda levels: prefix + "".join(text[levels[name]] for name, text in parts.items())


def test_a_part_whose_text_did_not_change_is_not_reported_shortened() -> None:
    parts = {"terms": TERMS, "labels": LABELS}
    levels, report = compact(
        _fit(10, ["terms", "labels"]),
        {name: len(texts) for name, texts in parts.items()},
        _render(parts),
        characters_per_token=4,
    )

    assert report.reductions == {"labels": 1}
    assert levels == {"terms": 0, "labels": 1}
    assert report.estimated_tokens_after < report.estimated_tokens_before


def test_a_selections_references_are_outside_the_budget() -> None:
    parts = {"labels": (LABELS[1],)}
    fits = -(-len(LABELS[1]) // 4)  # the text alone fits; with the reference line it would not
    levels, report = compact(
        _fit(fits, []),
        {"labels": 1},
        _render(parts, REFERENCE),
        characters_per_token=4,
        exempt_characters=len(REFERENCE),
    )

    assert levels == {"labels": 0}
    assert report.estimated_tokens_before == report.estimated_tokens_after <= fits
