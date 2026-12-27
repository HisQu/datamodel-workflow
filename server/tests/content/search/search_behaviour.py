"""The behaviour cases of `search_behaviour_cases.toml`, read into typed cases and a corpus
import. The file is plain data so that another engine's owner can run the same cases; this
module is only how DMW's tests read it."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from dmw.content.public.corpus import (
    AttachedData,
    AttachedKind,
    AttachedState,
    AttachedWith,
    CitationForm,
    CorpusImportRecord,
    LabelMark,
    LabelPlace,
    LabelRef,
    SearchScoring,
    SegmentationConfiguration,
)
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef
from tests.content.fictional_corpora import REGISTER_SEGMENTATION

CASES_FILE: Final = Path(__file__).with_name("search_behaviour_cases.toml")
_LABEL_LIST: Final = VersionRef(
    ItemId.parse("0195f2a0-0000-7000-8000-000000000001"), GitObjectId("1" * 40)
)


@dataclass(frozen=True, slots=True)
class BehaviourCase:
    case_id: str
    meaning: str
    query: str
    hits: frozenset[str] | None
    """The keys found, in any order; `None` when the case states only which comes first."""
    by_key: frozenset[str]
    """Those of them that a key or a citation found."""
    first: str | None
    fuzzy: bool
    scoring: SearchScoring
    equal_scores: bool
    refused: bool
    cleared: bool
    red: frozenset[str]
    """The engines (`SearchEngine` values) that don't mean this yet."""
    red_because: str
    unit: str | None
    """The kind of segment a hit is (#218); `None`: the whole document."""
    segment: str | None
    """The kind of segment searched (F141); `None`: the whole document."""
    attached: AttachedWith | None
    """The labels chosen in the filter."""


def _entry_text(entry: dict[str, object]) -> str:
    """A register entry as DMW imports it: the head, then numbered parts, which the cases'
    segmentation cuts into one segment each."""
    parts = entry.get("parts", [])
    assert isinstance(parts, list)
    numbered = [f"{number}. {text}" for number, text in enumerate(parts, start=1)]
    return "\n".join([str(entry["head"]), *numbered])


def _case(raw: dict[str, object]) -> BehaviourCase:
    hits = raw.get("hits")
    red = raw.get("red", [])
    by_key = raw.get("by_key", [])
    assert isinstance(red, list)
    assert isinstance(by_key, list)
    assert hits is None or isinstance(hits, list)
    assert (hits is None) != ("first" not in raw), f"{raw['id']}: `hits` or `first`, not both"
    return BehaviourCase(
        case_id=str(raw["id"]),
        meaning=str(raw["meaning"]),
        query=str(raw["query"]),
        hits=None if hits is None else frozenset(map(str, hits)),
        by_key=frozenset(map(str, by_key)),
        first=None if "first" not in raw else str(raw["first"]),
        fuzzy=bool(raw.get("fuzzy", False)),
        scoring=SearchScoring(str(raw.get("scoring", SearchScoring.BM25))),
        equal_scores=bool(raw.get("equal_scores", False)),
        refused=bool(raw.get("refused", False)),
        cleared=bool(raw.get("cleared", False)),
        red=frozenset(map(str, red)),
        red_because=str(raw.get("red_because", "")),
        unit=None if "unit" not in raw else str(raw["unit"]),
        segment=None if "segment" not in raw else str(raw["segment"]),
        attached=_chosen(raw.get("labels")),
    )


def _chosen(labels: object) -> AttachedWith | None:
    """The filter with these labels chosen: `place`, or in one kind of segment `head:place`."""
    if labels is None:
        return None
    assert isinstance(labels, list)
    named = [str(label).rpartition(":") for label in labels]
    return AttachedWith(
        kinds=frozenset(),
        labels=frozenset(LabelRef(_LABEL_LIST.item_id, key) for kind, _, key in named if not kind),
        terms=frozenset(),
        accepted_only=False,
        placed=frozenset(
            LabelPlace(LabelRef(_LABEL_LIST.item_id, key), kind) for kind, _, key in named if kind
        ),
    )


def _read() -> dict[str, object]:
    with CASES_FILE.open("rb") as cases_file:
        return tomllib.load(cases_file)


def behaviour_records() -> tuple[CorpusImportRecord, ...]:
    """The cases' corpus, one record per register entry."""
    corpus = _read()["corpus"]
    assert isinstance(corpus, dict)
    return tuple(
        CorpusImportRecord(key=str(entry["key"]), text=_entry_text(entry))
        for entry in corpus["entries"]
    )


def behaviour_segmentation() -> SegmentationConfiguration:
    """How the cases' corpus is cut, into a head and parts, and how its parts are cited."""
    corpus = _read()["corpus"]
    assert isinstance(corpus, dict)
    citation = CitationForm.model_validate(corpus["citation"])
    rule = REGISTER_SEGMENTATION.rules["entry"].model_copy(update={"repeated_segment_type": "part"})
    return REGISTER_SEGMENTATION.model_copy(
        update={"rules": {"entry": rule}, "citation_forms": (citation,)}
    )


def behaviour_attached(keys: dict[str, ItemId]) -> list[AttachedData]:
    """What the cases' corpus says is attached to its entries, for the entries' item IDs:
    one accepted annotation per label, one accepted extraction result per statement."""
    corpus = _read()["corpus"]
    assert isinstance(corpus, dict)
    attached = [
        AttachedData(
            document=keys[str(raw["key"])],
            kind=AttachedKind.ANNOTATION,
            state=AttachedState.ACCEPTED,
            label_list=_LABEL_LIST,
            labels=frozenset({(label := LabelRef(_LABEL_LIST.item_id, str(raw["label"])))}),
            terms=frozenset(),
            label_marks=frozenset(
                {LabelMark(label, SegmentPath.parse(str(raw["in"])), str(raw["quote"]))}
            ),
        )
        for raw in corpus.get("labels", [])
    ]
    attached.extend(
        AttachedData(
            document=keys[str(raw["key"])],
            kind=AttachedKind.EXTRACTION_RESULT,
            state=AttachedState.ACCEPTED,
            label_list=None,
            labels=frozenset(),
            terms=frozenset(),
            texts=frozenset({str(raw["says"])}),
        )
        for raw in corpus.get("statements", [])
    )
    return attached


def behaviour_cases() -> tuple[BehaviourCase, ...]:
    cases = _read()["cases"]
    assert isinstance(cases, list)
    return tuple(_case(raw) for raw in cases)
