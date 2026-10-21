"""pySHACL on rdflib graphs or on an Oxigraph store (`oxigraph_dataset.py`).

pySHACL's own inference is off (the closure comes from `check_graphs.py`), SHACL-AF is off
so no shape can add triples to the shared graph, and JavaScript is off. With all three
off, pySHACL validates the graph in place without copying or changing it.
"""

from __future__ import annotations

import pyshacl
from pyshacl.errors import ConstraintLoadError, ReportableRuntimeError, ShapeLoadError
from rdflib import Graph

from dmw.data.checks.outcomes import CheckCannotRun
from dmw.kernel.checks import CannotRunReason


def pyshacl_results(data: Graph, shapes: Graph) -> Graph:
    """The results graph; `CheckCannotRun` if the shapes cannot be used."""
    try:
        _conforms, results_graph, _text = pyshacl.validate(
            data,
            shacl_graph=shapes,
            inference="none",
            advanced=False,
            js=False,
            meta_shacl=False,
            abort_on_first=False,
            allow_infos=True,
            allow_warnings=True,
            debug=False,
        )
    except (ShapeLoadError, ConstraintLoadError, ReportableRuntimeError) as error:
        raise CheckCannotRun(
            CannotRunReason.INVALID_SHAPES, f"The shapes cannot be used: {error}"
        ) from error
    if not isinstance(results_graph, Graph):
        raise CheckCannotRun(CannotRunReason.ENGINE_FAILED, "pySHACL returned no report graph.")
    return results_graph
