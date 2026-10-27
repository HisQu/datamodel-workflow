"""Run each arm over the gold entries and score it: exact-IRI recall of the expected classes
and properties, slice size in terms, card tokens and Turtle tokens.

Arms:

- `whole ontology`: every term, the positive control (is every gold label in the ontology?);
- `text only`: the slice from the entry's text and its expanded reading, no examples;
- `text + 3 similar examples`: as the modelling Workflow hands over three similar accepted
  examples. Here they are the three other gold entries whose text anchors overlap most with
  this entry's (Jaccard), and their gold terms stand in for their models. **Optimistic**: the
  gold entries share one annotator's choices, while a project's examples have many authors.

Turtle tokens are characters / 2.5, haiu's own estimate, over the slice's terms read at depth
0 (their triples with whole axioms), so they compare with haiu's recorded token counts. Card
tokens are the slice text's own estimate (characters / 4): what a prompt reads.
"""

from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.reads import ontology_slice
from dmw.content.ontology.slice.model import ExampleEvidence, SliceRequest
from dmw.content.ontology.slice.render import estimated_tokens, slice_text
from dmw.content.ontology.slice.selection import select_ontology_slice
from dmw.content.ontology.slice.surfaces import TextUnit

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.ontology.slice.selection import SliceIndex

    from dmw_slice_eval.gold import EntryText, GoldEntry

HAIU_CHARACTERS_PER_TOKEN: Final = 2.5
SIMILAR_EXAMPLES: Final = 3

type Select = Callable[[int, "Case"], tuple[frozenset[str], int]]


@dataclass(frozen=True, slots=True)
class Case:
    gold: GoldEntry
    text: EntryText
    classes: frozenset[str]
    properties: frozenset[str]


@dataclass(frozen=True, slots=True)
class Outcome:
    entry: str
    iris: frozenset[str]
    card_tokens: int
    turtle_tokens: int
    class_hits: int
    property_hits: int
    missed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ArmResult:
    arm: str
    outcomes: tuple[Outcome, ...]

    def row(self, cases: Sequence[Case]) -> str:
        classes = sum(o.class_hits for o in self.outcomes)
        properties = sum(o.property_hits for o in self.outcomes)
        terms = [len(o.iris) for o in self.outcomes]
        density = (classes + properties) / max(sum(terms), 1)
        return (
            f"| {self.arm} | {classes}/{sum(len(c.classes) for c in cases)} | "
            f"{properties}/{sum(len(c.properties) for c in cases)} | "
            f"{statistics.mean(terms):.0f} | "
            f"{statistics.median(o.card_tokens for o in self.outcomes):,.0f} | "
            f"{statistics.mean(o.turtle_tokens for o in self.outcomes):,.0f} | {density:.2f} |"
        )


def expand(text: str, table: Sequence[tuple[str, str]]) -> str:
    """v1's abbreviation rule (`embedding.resolve_abbreviations.resolve_text_with_abbreviations`):
    drop full stops, then replace whole words, longest abbreviation first, ignoring case. For
    matching only; DMW's step uses the pinned package and its source map."""
    out = text.replace(".", "")
    for short, written_out in table:
        pattern = r"\b" + re.escape(short.replace(".", "").strip()) + r"\b"
        out = re.sub(pattern, written_out.strip(), out, flags=re.IGNORECASE)
    return out


def load_abbreviations(path: Path) -> list[tuple[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    pairs = [(v["Abkuerzung"].strip(), v["Ausformulierung"]) for v in data.values()]
    return sorted(pairs, key=lambda pair: -len(pair[0]))


def units(text: EntryText, table: Sequence[tuple[str, str]]) -> tuple[TextUnit, ...]:
    original = [
        TextUnit(text=text.header, segment="head", expanded=False),
        TextUnit(text=text.sublemma, segment="subentry", expanded=False),
    ]
    expanded = [replace(u, text=expand(u.text, table), expanded=True) for u in original]
    return tuple(u for u in (*original, *expanded) if u.text.strip())


def similar(
    cases: Sequence[Case], position: int, anchors: Sequence[frozenset[str]]
) -> tuple[ExampleEvidence, ...]:
    """The other entries whose text anchors overlap most with this entry's."""
    mine = anchors[position]

    def overlap(other: int) -> float:
        union = mine | anchors[other]
        return len(mine & anchors[other]) / len(union) if union else 0.0

    others = sorted((i for i in range(len(cases)) if i != position), key=lambda i: (-overlap(i), i))
    return tuple(
        ExampleEvidence(
            reference=f"gold:{cases[i].gold.entry}", terms=cases[i].classes | cases[i].properties
        )
        for i in others[:SIMILAR_EXAMPLES]
    )


def slicer(
    index: SliceIndex,
    table: Sequence[tuple[str, str]],
    cases: Sequence[Case],
    anchors: Sequence[frozenset[str]] = (),
) -> Select:
    def select(position: int, case: Case) -> tuple[frozenset[str], int]:
        request = SliceRequest(
            units=units(case.text, table),
            similar_examples=similar(cases, position, anchors) if anchors else (),
        )
        selected = select_ontology_slice(index, request)
        cost = estimated_tokens(slice_text(selected, index.names, index.graph, version=None))
        return frozenset(selected.iris()), cost

    return select


def run_arm(
    name: str,
    cases: Sequence[Case],
    model: ModelGraph,
    select: Select,
    labels: Callable[[str], str],
) -> ArmResult:
    outcomes = []
    for position, case in enumerate(cases):
        iris, cards = select(position, case)
        expected = case.classes | case.properties
        turtle = ontology_slice(model, sorted(iris), depth=0).turtle if iris else ""
        outcomes.append(
            Outcome(
                entry=case.gold.entry,
                iris=iris,
                card_tokens=cards,
                turtle_tokens=round(len(turtle) / HAIU_CHARACTERS_PER_TOKEN),
                class_hits=len(case.classes & iris),
                property_hits=len(case.properties & iris),
                missed=tuple(sorted(labels(i) for i in expected - iris)),
            )
        )
    return ArmResult(arm=name, outcomes=tuple(outcomes))
