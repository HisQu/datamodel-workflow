"""The behaviour cases of `search_behaviour_cases.toml`, read into typed cases and a corpus
import. The file is plain data so that another engine's owner can run the same cases; this
module is only how DMW's tests read it."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from dmw.content.public.corpus import CorpusImportRecord

CASES_FILE: Final = Path(__file__).with_name("search_behaviour_cases.toml")


class Scoring(StrEnum):
    """How an engine scores a hit: BM25, v2's only order today, or v1's `constant`."""

    BM25 = "bm25"
    CONSTANT = "constant"


@dataclass(frozen=True, slots=True)
class BehaviourCase:
    case_id: str
    meaning: str
    query: str
    hits: frozenset[str] | None
    """The keys found, in any order; `None` when the case states only which comes first."""
    first: str | None
    fuzzy: bool
    scoring: Scoring
    equal_scores: bool
    red: frozenset[str]
    """The engines (`SearchEngine` values) that don't mean this yet."""
    red_because: str


def _entry_text(entry: dict[str, object]) -> str:
    """A register entry as DMW imports it: the head, then numbered subentries, which the
    register segmentation cuts into one segment each."""
    subentries = entry.get("subentries", [])
    assert isinstance(subentries, list)
    numbered = [f"{number}. {text}" for number, text in enumerate(subentries, start=1)]
    return "\n".join([str(entry["head"]), *numbered])


def _case(raw: dict[str, object]) -> BehaviourCase:
    hits = raw.get("hits")
    red = raw.get("red", [])
    assert isinstance(red, list)
    assert hits is None or isinstance(hits, list)
    assert (hits is None) != ("first" not in raw), f"{raw['id']}: `hits` or `first`, not both"
    return BehaviourCase(
        case_id=str(raw["id"]),
        meaning=str(raw["meaning"]),
        query=str(raw["query"]),
        hits=None if hits is None else frozenset(map(str, hits)),
        first=None if "first" not in raw else str(raw["first"]),
        fuzzy=bool(raw.get("fuzzy", False)),
        scoring=Scoring(str(raw.get("scoring", Scoring.BM25))),
        equal_scores=bool(raw.get("equal_scores", False)),
        red=frozenset(map(str, red)),
        red_because=str(raw.get("red_because", "")),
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


def behaviour_cases() -> tuple[BehaviourCase, ...]:
    cases = _read()["cases"]
    assert isinstance(cases, list)
    return tuple(_case(raw) for raw in cases)
