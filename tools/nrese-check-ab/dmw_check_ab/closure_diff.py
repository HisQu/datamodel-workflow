"""What the two closures contain, when their counts differ: `python -m dmw_check_ab.closure_diff
--image IMAGE --case CASE_ID`. Prints a Markdown summary.

DMW's closure is `reasonable`'s OWL 2 RL output (raw), then DMW drops `rdf:type owl:Thing`
and every triple whose subject is a W3C vocabulary term (checks.md). NRESE's is what
`CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }` returns after its commit-time materialisation.
Only triples without blank nodes are compared (blank-node labels are the reasoners' own);
the others are counted per side.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from typing import TYPE_CHECKING, Final

import reasonable
from dmw.data.checks.dataset.triple_lines import is_bookkeeping
from rdflib import BNode, Graph

from dmw_check_ab.cases import build_case
from dmw_check_ab.nrese_draft import n_triples
from dmw_check_ab.nrese_repository import REPOSITORY
from dmw_check_ab.nrese_server import CONTAINER_PREFIX, NreseServer

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from rdflib.term import Node

type Triple = tuple[Node, Node, Node]

_LISTED: Final = 8
_TIMEOUT_SECONDS: Final = 900


def _line(triple: Triple) -> str:
    return " ".join(term.n3() for term in triple)


def _without_blank_nodes(triples: Iterable[Triple]) -> set[str]:
    return {_line(triple) for triple in triples if not any(isinstance(t, BNode) for t in triple)}


def dmw_closure(sources_graph: Graph) -> tuple[list[Triple], list[Triple]]:
    """`reasonable`'s triples, and those DMW keeps (asserted ones, and the inferred ones that
    are not bookkeeping)."""
    reasoner = reasonable.PyReasoner()
    reasoner.from_graph(sources_graph)
    raw: list[Triple] = reasoner.reason()
    kept = [
        triple
        for triple in raw
        if triple in sources_graph or not is_bookkeeping(" ".join(term.n3() for term in triple))
    ]
    return raw, kept


def nrese_closure(server: NreseServer, text: str) -> Graph:
    status, payload = server.request(
        "PUT",
        f"{REPOSITORY}/data?default",
        text.encode(),
        "application/n-triples",
        _TIMEOUT_SECONDS,
    )
    if status not in (200, 204):
        message = f"NRESE refused the load: HTTP {status} {payload[:200]!r}"
        raise RuntimeError(message)
    status, payload = server.request(
        "POST",
        f"{REPOSITORY}/query",
        b"CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }",
        "application/sparql-query",
        _TIMEOUT_SECONDS,
        accept="application/n-triples",
    )
    if status != 200:
        message = f"NRESE refused the query: HTTP {status} {payload[:200]!r}"
        raise RuntimeError(message)
    graph = Graph(bind_namespaces="none")
    graph.parse(data=payload, format="nt")
    return graph


def _by_predicate(lines: Iterable[str]) -> Counter[str]:
    return Counter(line.split(" ")[1] for line in lines)


def summarise(
    case_id: str, asserted: Graph, ours_raw: Sequence[Triple], ours: Sequence[Triple], theirs: Graph
) -> str:
    ours_set, raw_set = _without_blank_nodes(ours), _without_blank_nodes(ours_raw)
    theirs_set = _without_blank_nodes(theirs)
    only_ours, only_theirs = ours_set - theirs_set, theirs_set - ours_set
    lines = [
        f"### Closures of `{case_id}`",
        "",
        "| Count | Triples |",
        "|---|---:|",
        f"| asserted | {len(asserted)} |",
        f"| DMW: `reasonable` output, raw | {len(ours_raw)} |",
        f"| DMW: closure kept (bookkeeping dropped) | {len(ours)} |",
        f"| NRESE: everything a `CONSTRUCT` returns | {len(theirs)} |",
        f"| without blank nodes: DMW kept / NRESE | {len(ours_set)} / {len(theirs_set)} |",
        f"| without blank nodes, in both | {len(ours_set & theirs_set)} |",
        f"| without blank nodes, only DMW kept | {len(only_ours)} |",
        f"| without blank nodes, only NRESE | {len(only_theirs)} |",
        "| only NRESE, but in `reasonable`'s raw output (DMW dropped them) | "
        f"{len(only_theirs & raw_set)} |",
        "",
    ]
    for title, extra in (("Only NRESE", only_theirs), ("Only DMW kept", only_ours)):
        lines += [f"{title}, by predicate (top {_LISTED}):", ""]
        counts = _by_predicate(extra)
        for predicate, count in counts.most_common(_LISTED):
            sample = next(line for line in sorted(extra) if line.split(" ")[1] == predicate)
            lines.append(f"- {count} x `{predicate}`, e.g. `{sample[:150]}`")
        lines.append("")
    return "\n".join(lines)


def main(arguments: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="dmw_check_ab.closure_diff")
    parser.add_argument("--image", required=True)
    parser.add_argument("--case", required=True)
    options = parser.parse_args(arguments)
    case = build_case(options.case)
    text, _ = n_triples(case.sources)
    asserted = Graph(bind_namespaces="none")
    asserted.parse(data=text, format="nt")
    raw, kept = dmw_closure(asserted)
    with NreseServer(options.image, f"{CONTAINER_PREFIX}-closure") as server:
        theirs = nrese_closure(server, text)
    sys.stdout.write(summarise(case.case_id, asserted, raw, kept, theirs) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
