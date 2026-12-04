"""The live modelling comparison: what a modelling agent names with v1's context, and with
the slice and the ontology tools.

`prompts` writes one planning prompt per entry and arm; `serve` answers the three ontology
tools over JSON lines for `live/modelling_turns.mjs`, which runs each prompt as one real
agent turn through the connector's ACP route; `score` reads the turns' answers and scores
them against the gold. Arms:

- `v1`: haiu's own retrieved Turtle for the entry (its archived run 264), in the prompt as
  OPA put it, no tools;
- `slice`: the slice (text + 3 similar examples) in the prompt, and `select_ontology_slice`,
  `read_ontology_slice` and `search_ontology_terms` to widen it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.reads import SliceWalk, ontology_slice
from dmw.content.ontology.schema_graph import Direction, Relation, schema_graph
from dmw.content.ontology.slice.model import SliceRequest, Tier
from dmw.content.ontology.slice.render import card, slice_text
from dmw.content.ontology.slice.selection import select_ontology_slice, slice_index
from dmw.content.ontology.slice.surfaces import TextUnit
from dmw.content.ontology.term_lookup import closure_entries, ranked_hits
from pydantic import BaseModel, JsonValue

from dmw_slice_eval.__main__ import RG_NAMESPACE, load_cases
from dmw_slice_eval.harness import Case, expand, load_abbreviations, similar, units
from dmw_slice_eval.ontology import load_model

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.ontology.schema_graph import SchemaGraph
    from dmw.content.ontology.slice.selection import SliceIndex

TRIGGERS: Final = (f"{RG_NAMESPACE}stringInRG", f"{RG_NAMESPACE}stringInRGX")
TASK: Final = """You plan how to model one entry of the Repertorium Germanicum, a register of \
papal documents, with an existing ontology. Name every existing class and property of the \
ontology that the model of this entry needs: the people, offices, institutions, places and \
grants the entry names, the event it records, its source reference, and the properties that \
connect them. Use only terms that appear in the ontology context below or in a tool result; \
never write a term from memory.

## The entry

Header: {header}
Sub-entry: {sublemma}

## The same entry with its abbreviations written out (for understanding only)

{expanded}

## Ontology context

{context}
{tools}
Answer with a short plan in plain words, then one fenced json block holding a JSON array of \
the terms you chose, as full IRIs or as prefixed names exactly as the context writes them.
"""
TOOLS_NOTE: Final = """
You may call select_ontology_slice, read_ontology_slice and search_ontology_terms to look
further. Stop as soon as everything the entry states has a term.
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dmw_slice_eval.live", description=__doc__)
    parser.add_argument("command", choices=("prompts", "serve", "score"))
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--ontology", type=Path, required=True)
    parser.add_argument("--abbreviations", type=Path, required=True)
    parser.add_argument("--haiu-retrieval", type=Path, help="haiu run 264's retrieval folder")
    parser.add_argument("--entries", default="RG 2/1,RG 5/1,RG 9/5650")
    parser.add_argument("--file", type=Path, required=True, help="prompts out, or results in")
    arguments = parser.parse_args(argv)
    model = load_model(arguments.ontology)
    index = slice_index(model, TRIGGERS)
    if arguments.command == "serve":
        serve(model, index)
        return 0
    cases, _ = load_cases(arguments.gold, arguments.workbook, model)
    table = load_abbreviations(arguments.abbreviations)
    if arguments.command == "prompts":
        wanted = arguments.entries.split(",")
        prompts = write_prompts(index, cases, table, arguments.haiu_retrieval, wanted)
        arguments.file.write_text(
            json.dumps(prompts, indent=1, ensure_ascii=False), encoding="utf-8"
        )
        return 0
    results = [
        TurnResult.model_validate(item)
        for item in json.loads(arguments.file.read_text(encoding="utf-8"))
    ]
    score(model, cases, results)
    return 0


class ToolArguments(BaseModel):
    text: str = ""
    iris: list[str] = []
    query: str = ""
    depth: int = 1
    relations: list[Relation] = []
    direction: Direction = Direction.BOTH
    connect: bool = False


class ToolRequest(BaseModel):
    id: int
    tool: str
    arguments: ToolArguments


class Cost(BaseModel):
    amount: float
    currency: str


class Usage(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    cost: Cost | None = None


class TurnResult(BaseModel):
    entry: str
    arm: str
    outcome: str
    model: str | None = None
    seconds: int = 0
    usage: Usage = Usage()
    tool_calls: list[dict[str, JsonValue]] = []
    answer: str = ""


def write_prompts(
    index: SliceIndex,
    cases: list[Case],
    table: list[tuple[str, str]],
    haiu: Path | None,
    wanted: list[str],
) -> list[dict[str, str]]:
    anchors = []
    for case in cases:
        selected = select_ontology_slice(index, SliceRequest(units=units(case.text, table)))
        anchors.append(frozenset(selected.iris()))
    prompts: list[dict[str, str]] = []
    for position, case in enumerate(cases):
        if case.gold.entry not in wanted:
            continue
        expanded = expand(f"{case.text.header} || {case.text.sublemma}", table)
        request = SliceRequest(
            units=units(case.text, table), similar_examples=similar(cases, position, anchors)
        )
        sliced = slice_text(
            select_ontology_slice(index, request), index.names, index.graph, version=None
        )
        arms = {"slice": (sliced, TOOLS_NOTE)}
        if haiu is not None:
            key = case.gold.entry.replace("RG ", "RG-").replace("/", "-")
            (turtle_file,) = haiu.glob(f"*-{key}-*.ttl")
            arms["v1"] = (
                "Retrieved ontology elements (Turtle):\n\n"
                + turtle_file.read_text(encoding="utf-8"),
                "",
            )
        for arm, (context, tools) in arms.items():
            text = TASK.format(
                header=case.text.header,
                sublemma=case.text.sublemma,
                expanded=expanded,
                context=context,
                tools=tools,
            )
            prompts.append({"entry": case.gold.entry, "arm": arm, "prompt": text})
    return prompts


def serve(model: ModelGraph, index: SliceIndex) -> None:
    graph = schema_graph(model)
    for line in sys.stdin:
        identifier = json.loads(line)["id"]
        try:
            request = ToolRequest.model_validate_json(line)
            text = answer(model, index, graph, request.tool, request.arguments)
        except ValueError as error:  # pydantic's ValidationError is a ValueError
            text = f"error: {error}"
        sys.stdout.write(json.dumps({"id": identifier, "text": text}) + "\n")
        sys.stdout.flush()


def answer(
    model: ModelGraph, index: SliceIndex, graph: SchemaGraph, tool: str, arguments: ToolArguments
) -> str:
    names = index.names
    iris = [_iri(model, name) for name in arguments.iris]
    if tool == "select_ontology_slice":
        text = arguments.text
        units = (TextUnit(text=text, segment=None, expanded=False),) if text.strip() else ()
        selected = select_ontology_slice(index, SliceRequest(units=units, hints=tuple(iris)))
        return slice_text(selected, names, graph, version=None)
    if tool == "search_ontology_terms":
        hits = ranked_hits(closure_entries(model, TRIGGERS), arguments.query, model.prefixes)
        found = [hit.term for hit in hits[:10]]
        return "\n".join(card(term, Tier.STRUCTURE, (), names, graph) for term in found) or "(none)"
    if tool == "read_ontology_slice":
        walk = SliceWalk(
            relations=frozenset(arguments.relations) or None,
            direction=arguments.direction,
            connect=arguments.connect,
        )
        content = ontology_slice(model, iris, depth=arguments.depth, graph=graph, walk=walk)
        lines = [card(term, Tier.STRUCTURE, (), names, graph) for term in content.terms]
        lines += [
            f"{names(e.source)} —{e.relation.value}→ {names(e.target)}" for e in content.edges
        ]
        return "\n".join(lines) or "(none)"
    message = f"unknown tool {tool}"
    raise ValueError(message)


def _iri(model: ModelGraph, name: str) -> str:
    name = name.strip().strip("<>")
    if name in model.terms:
        return name
    prefix, _, local = name.partition(":")
    namespace = model.prefixes.get(prefix)
    return f"{namespace}{local}" if namespace is not None and local else name


def score(model: ModelGraph, cases: list[Case], results: list[TurnResult]) -> None:
    by_entry = {case.gold.entry: case for case in cases}
    out = sys.stdout
    out.write("| Entry | Arm | Outcome | Classes | Properties | Named | Invented | Tool calls | ")
    out.write("Model | Input tokens | Cached | Output tokens | Cost | Seconds |\n")
    out.write("|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|\n")
    totals: dict[str, list[int]] = {}
    for result in results:
        case = by_entry[result.entry]
        iris = {_iri(model, name) for name in named_terms(result.answer)}
        invented = [i for i in iris if i not in model.terms]
        usage = result.usage
        cost = "" if usage.cost is None else f"{usage.cost.amount:.4f} {usage.cost.currency}"
        row = [
            len(case.classes & iris),
            len(case.classes),
            len(case.properties & iris),
            len(case.properties),
            len(iris),
            len(invented),
            len(result.tool_calls),
            usage.input_tokens or 0,
            usage.output_tokens or 0,
        ]
        totals[result.arm] = [
            a + b for a, b in zip(totals.get(result.arm, [0] * 9), row, strict=True)
        ]
        out.write(
            f"| {case.gold.entry} | {result.arm} | {result.outcome} | "
            f"{len(case.classes & iris)}/{len(case.classes)} | "
            f"{len(case.properties & iris)}/{len(case.properties)} | {len(iris)} | "
            f"{len(invented)} | {len(result.tool_calls)} | {result.model} | "
            f"{usage.input_tokens} | {usage.cached_input_tokens} | {usage.output_tokens} | "
            f"{cost} | {result.seconds} |\n"
        )
    out.write("\n| Arm | Classes | Properties | Named | Invented | Tool calls | Input tokens | ")
    out.write("Output tokens |\n|---|---:|---:|---:|---:|---:|---:|---:|\n")
    for arm, (c, c_all, p, p_all, named, invented_total, calls, used, written) in totals.items():
        out.write(
            f"| {arm} | {c}/{c_all} | {p}/{p_all} | {named} | {invented_total} | {calls} | "
            f"{used:,} | {written:,} |\n"
        )


def named_terms(answer_text: str) -> list[str]:
    """The terms in the answer's last json block; none if it has no readable one."""
    blocks = re.findall(r"```json\s*(.*?)```", answer_text, flags=re.DOTALL)
    if not blocks:
        return []
    try:
        named = json.loads(blocks[-1])
    except json.JSONDecodeError:
        return []
    return [str(item) for item in named] if isinstance(named, list) else []


if __name__ == "__main__":
    raise SystemExit(main())
