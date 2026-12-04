"""Johannes's two step axes in the process ontology (30 Oct 11:35; WD-1+3): whether a
placement needs a person (`dmwp:needsPersonInput`) and whether an LLM carries out part of a
step version (`dmwp:involvesLlm`); and whether a run may skip a placement, as no later step
requires what it delivers (`dmwp:skippable`; Johannes, 13 Nov 20:12; built provisionally,
awaiting acceptance). Module B's step plans and declarations decide them
(`declarations/input_sources.py`, `step_needs.py`, `step_declarations.uses_llm`); these
statements only write them, with the content version, since they need pins resolved. Pure.

All are written true and false: in an open world a missing statement says nothing. A step
version whose tool doesn't resolve has no `involvesLlm`, a Workflow whose pins don't resolve
no `needsPersonInput` or `skippable`. A placement inside a sub-workflow has neither in the
outer Workflow: its coverage there depends on the outer defaults, and the graph has no node
for it in that context; its own sub-workflow version states them as placed there.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.declarations.fitting import workflow_defaults_by_destination
from dmw.content.process.declarations.input_sources import NOTHING_RAN, step_plans
from dmw.content.process.declarations.step_axes import uses_llm
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.step_needs import needed_steps
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.graph.declaration_triples import boolean_literal, resolved_tool
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.instance_iris import workflow_step_of

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.declarations.input_sources import StepPlan, WiringFacts
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.graph.declaration_triples import BuiltinTools, Statement
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri
    from dmw.kernel.refs import VersionRef


def step_axis_statements(
    versions: Iterable[ProcessItemVersion],
    iris: InstanceIris,
    builtin_tools: BuiltinTools,
    pinned_items: Mapping[VersionRef, ProcessContent | None],
    types: TypeModel,
) -> Iterator[Statement]:
    """The axes of the steps and Workflows among `versions`, their pins resolved among them,
    the definitions they pin that no tree holds (`pinned_items`) and the built-in tools.
    `types`: the content version's type model, which says what each input fills."""
    contents = {version.reference: version.content for version in versions}
    resolved = {**pinned_items, **contents}

    def tool_of(definition: StepDefinition) -> ToolInterface | None:
        return resolved_tool(definition, resolved.get, builtin_tools)

    for reference, content in contents.items():
        subject = iris.item_version(reference)
        if isinstance(content, StepContent):
            uses = uses_llm(content.definition, tool_of(content.definition))
            if uses is not None:
                yield subject, DMWP.term("involvesLlm"), boolean_literal(uses)
        elif isinstance(content, WorkflowContent):
            yield from _placements(subject, reference, resolved, tool_of, types)


def _placements(
    subject: Iri,
    reference: VersionRef,
    contents: Mapping[VersionRef, ProcessContent | None],
    tool_of: Callable[[StepDefinition], ToolInterface | None],
    types: TypeModel,
) -> Iterator[Statement]:
    """Whether each step the Workflow places itself needs a person, and whether a run may
    skip it, by its plan before anything ran."""
    try:
        flat = flatten_workflow(reference, contents.get, maximum_depth=len(contents))
    except DmwError as error:
        if error.code is not ErrorCode.DEFINITION_INVALID:
            raise
        return  # A Workflow's pinned library may no longer be bound.
    declarations = {
        step.key: step_declarations(step.definition, tool_of(step.definition))
        for step in flat.steps
    }
    defaults = workflow_defaults_by_destination(flat, contents.get)

    def planned(facts: WiringFacts) -> tuple[StepPlan, ...]:
        return step_plans(flat, declarations, defaults, facts, types=types)

    plans = planned(NOTHING_RAN)
    needed = needed_steps(flat, planned, NOTHING_RAN)
    for step, plan in zip(flat.steps, plans, strict=True):
        placed_by, key = flat.placement(step)
        if placed_by == reference:
            placed = workflow_step_of(subject, key)
            yield placed, DMWP.term("needsPersonInput"), boolean_literal(plan.needs_person)
            yield placed, DMWP.term("skippable"), boolean_literal(not needed.get(step.key))
