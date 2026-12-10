"""Item tools in the process graph (process-governance.md PG-2). Pure.

What the graph says of a tool version: its runtime and its interface (`tool_statements`); that
an item version pins one is a pin like any other (`pin_triples.py`). A tool version in a module's
tree is described with the rest of its item (`item_triples.py`). One that an item pins but no
tree holds, such as an older version, gets only what its pinners rely on: its name, runtime and
interface. Not its digest, so the process shapes still judge only the versions the graph
describes, and not its item's state, which the item's version in the tree gives.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.graph.declaration_triples import tool_statements
from dmw.content.process.graph.version_triples import VersionTriples
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import SCHEMA

if TYPE_CHECKING:
    from dmw.content.process.tools import ToolContent
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri, Quad
    from dmw.kernel.refs import VersionRef


def tool_facts(triples: VersionTriples, subject: Iri, tool: ToolContent) -> None:
    """A tool version's runtime and interface, its outputs' labels and descriptions and its
    translations of them included."""
    triples.add(subject, SCHEMA["runtimePlatform"], Literal(tool.runtime.value))
    for statement in tool_statements(subject, tool.interface(), tool.outputs, tool.translations):
        triples.add(*statement)


def pinned_tool_quads(
    reference: VersionRef, tool: ToolContent, iris: InstanceIris
) -> tuple[Quad, ...]:
    """A tool version an item pins that no module's tree holds: its name, runtime and
    interface, in its own named graph."""
    subject = iris.item_version(reference)
    triples = VersionTriples(subject)
    triples.add(subject, SCHEMA["name"], Literal(tool.name))
    tool_facts(triples, subject, tool)
    return tuple(triples.quads)
