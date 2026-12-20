"""The one printing of the port (`ports.py`), shared by the engines below it: a term, a line and
an answer's value are written as Oxigraph writes them (pyoxigraph), so they read the same
whichever engine gave them. The rules above the port never parse or print RDF."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pyoxigraph

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.data.checks.dataset.ports import TripleLine

N_TRIPLES: Final = pyoxigraph.RdfFormat.N_TRIPLES
_PROBE: Final = "<urn:dmw:check-run:probe>"


def term_text(text: str) -> str | None:
    """`text` as one N-Triples term in the one printing; `None` if it does not parse as one."""
    try:
        (quad,) = pyoxigraph.parse(f"{_PROBE} {_PROBE} {text} .", N_TRIPLES)
    except (SyntaxError, ValueError):
        return None
    return str(quad.object)


def value_text(term: object) -> str | None:
    """An answer's value in the one printing; `None` when unbound."""
    return None if term is None else str(term)


def n_triples_text(lines: Iterable[TripleLine]) -> str:
    return "".join(f"{line} .\n" for line in lines)


def bounded[ValueT](values: Iterable[ValueT], maximum: int) -> tuple[list[ValueT], bool]:
    """At most `maximum` values, and whether more were left."""
    collected: list[ValueT] = []
    for value in values:
        if len(collected) >= maximum:
            return collected, True
        collected.append(value)
    return collected, False
