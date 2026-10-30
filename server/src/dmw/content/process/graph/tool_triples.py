"""Item tools in the process graph (process-governance.md PG-2). Pure.

Which exact tool versions an item version pins (`dmwp:usesTool`), and what the graph says of a
tool version: its runtime and its interface (`tool_statements`). A tool version in a module's
tree is described with the rest of its item (`item_triples.py`). One that an item pins but no
tree holds, such as an older version, gets only what its pinners rely on: its name, runtime and
interface. Not its digest, so the process shapes still judge only the versions the graph
describes, and not its item's state, which the item's version in the tree gives.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.graph.declaration_triples import tool_statements
from dmw.content.process.graph.version_triples import VersionTriples
from dmw.content.process.skills import BundledTool, SkillContent
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import SCHEMA
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.tools import ToolContent
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri, Quad


def tool_pins(content: ProcessContent) -> tuple[VersionRef, ...]:
    """The exact item tool versions a version runs or bundles (`dmwp:usesTool`): an agent
    step's item tools, a tool step's item tool, a skill's bundled tools."""
    match content:
        case StepContent(definition=AgentStepDefinition(tools=tools)):
            return tuple(VersionRef.parse(tool) for tool in tools.item_tools)
        case StepContent(definition=ToolStepDefinition(tool_reference=VersionRef() as tool)):
            return (tool,)
        case SkillContent(files=files):
            return tuple(
                VersionRef.parse(bundled.tool)
                for bundled in files
                if isinstance(bundled, BundledTool)
            )
        case _:
            return ()


def tool_facts(triples: VersionTriples, subject: Iri, tool: ToolContent) -> None:
    """A tool version's runtime and interface, its outputs' descriptions included."""
    triples.add(subject, SCHEMA["runtimePlatform"], Literal(tool.runtime.value))
    descriptions = {name: output.description for name, output in tool.outputs.items()}
    for statement in tool_statements(subject, tool.interface(), descriptions):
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
