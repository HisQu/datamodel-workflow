"""Evaluate the ontology slice on a gold set: `python -m dmw_slice_eval --help`."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Final, TextIO

from dmw.content.ontology.slice.selection import slice_index
from dmw.content.ontology.slice.surfaces import SurfaceProperties

from dmw_slice_eval.gold import load_gold, read_entry_texts
from dmw_slice_eval.harness import Case, load_abbreviations, run_arm, slicer
from dmw_slice_eval.ontology import LabelResolver, load_model

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph

    from dmw_slice_eval.harness import ArmResult

RG_NAMESPACE: Final = "http://hisqu.de/rg_ontology/ontology/"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dmw_slice_eval", description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--workbook", type=Path, required=True, help="the gold's haiu workbook")
    parser.add_argument("--ontology", type=Path, required=True, help="the ontology as Turtle")
    parser.add_argument("--abbreviations", type=Path, required=True, help="eindeutigeAbk.json")
    parser.add_argument("--results", type=Path, help="write per-entry results as JSON here")
    arguments = parser.parse_args(argv)

    model = load_model(arguments.ontology)
    cases, unresolved = load_cases(arguments.gold, arguments.workbook, model)
    index = slice_index(
        model,
        SurfaceProperties(
            triggers=(f"{RG_NAMESPACE}stringInRG",),
            expanded_triggers=(f"{RG_NAMESPACE}stringInRGX",),
        ),
    )
    table = load_abbreviations(arguments.abbreviations)

    def label(iri: str) -> str:
        term = model.terms.get(iri)
        return term.labels[0].text if term is not None and term.labels else iri

    every = frozenset(model.terms)
    whole = run_arm("whole ontology (control)", cases, model, lambda _p, _c: (every, 0), label)
    text_only = run_arm("text only", cases, model, slicer(index, table, cases), label)
    anchors = [o.iris for o in text_only.outcomes]
    with_examples = run_arm(
        "text + 3 similar examples", cases, model, slicer(index, table, cases, anchors), label
    )
    arms = [whole, text_only, with_examples]
    write_report(sys.stdout, model, cases, unresolved, arms)
    if arguments.results is not None:
        payload = [
            {
                "arm": a.arm,
                "outcomes": [{**asdict(o), "iris": sorted(o.iris)} for o in a.outcomes],
            }
            for a in arms
        ]
        arguments.results.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return 0


def load_cases(gold_path: Path, workbook: Path, model: ModelGraph) -> tuple[list[Case], list[str]]:
    gold = load_gold(gold_path)
    texts = read_entry_texts(workbook)
    resolver = LabelResolver(model)
    unresolved: list[str] = []
    cases: list[Case] = []
    for entry in gold.entries:
        found: dict[bool, set[str]] = {False: set(), True: set()}
        for expected, labels in ((False, entry.classes), (True, entry.properties)):
            for label in labels:
                iri = resolver.resolve(
                    gold.migrations.get(label, label), property_expected=expected
                )
                if iri is None:
                    unresolved.append(f"{entry.entry}: {label}")
                else:
                    found[expected].add(iri)
        cases.append(
            Case(
                gold=entry,
                text=texts[entry.entry],
                classes=frozenset(found[False]),
                properties=frozenset(found[True]),
            )
        )
    return cases, unresolved


def write_report(
    out: TextIO,
    model: ModelGraph,
    cases: list[Case],
    unresolved: list[str],
    arms: list[ArmResult],
) -> None:
    classes = sum(len(c.classes) for c in cases)
    properties = sum(len(c.properties) for c in cases)
    out.write(f"Ontology: {len(model.terms)} terms; gold: {classes} class and {properties} ")
    out.write(f"property occurrences resolved; unresolved: {unresolved or 'none'}.\n\n")
    out.write("| Arm | Classes | Properties | Terms (mean) | Card tokens (median) | ")
    out.write("Turtle tokens (mean, chars/2.5) | Gold per term |\n")
    out.write("|---|---:|---:|---:|---:|---:|---:|\n")
    out.writelines(arm.row(cases) + "\n" for arm in arms)
    for arm in arms[1:]:
        out.write(f"\nMisses, {arm.arm}:\n")
        out.writelines(
            f"  {outcome.entry:10} {', '.join(outcome.missed) or '-'}\n" for outcome in arm.outcomes
        )


if __name__ == "__main__":
    raise SystemExit(main())
