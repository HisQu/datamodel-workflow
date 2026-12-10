"""Item tools in the process graph (process-governance.md PG-2). Pure.

What the graph says of a tool version: its runtime and its interface (`tool_statements`); that
an item version pins one is a pin like any other (`pin_triples.py`). A tool version in a module's
tree is described with the rest of its item (`item_triples.py`). One that an item pins but no
tree holds, such as an older version, gets the same without its digest or its item's state
(`item_triples.pinned_version_quads`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.graph.declaration_triples import tool_statements
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import SCHEMA

if TYPE_CHECKING:
    from dmw.content.process.graph.version_triples import VersionTriples
    from dmw.content.process.tools import ToolContent
    from dmw.kernel.rdf import Iri


def tool_facts(triples: VersionTriples, subject: Iri, tool: ToolContent) -> None:
    """A tool version's runtime and interface, its outputs' labels and descriptions and its
    translations of them included."""
    triples.add(subject, SCHEMA["runtimePlatform"], Literal(tool.runtime.value))
    for statement in tool_statements(subject, tool.interface(), tool.outputs, tool.translations):
        triples.add(*statement)
