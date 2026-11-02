"""Rules of a Workflow definition, checked with the other cross-item rules
(`definition_rules.py`; W-12, workflows.md invariant 4, ADR-0043 D4 and D6; the abstract
steps and the typed wiring built provisionally, awaiting acceptance).

Two layers. **Structural, for every Workflow:** its steps, sub-workflows and bound
definitions resolve; a talk step is never placed or bound; a use binds only abstract steps
the nested version places and every required one, each with a version of a class it accepts
that leaves nothing abstract itself (B-1 to B-3); every wire it writes reaches an open slot
that nothing else fills, and nothing is left over (B-4 to B-7, by flattening it with its own
abstract steps left open); its own wires fit. **Flat, for a concrete Workflow:** the draft is
flattened and checked as a run sees it: every flat wire fits by ADR-0032 D7 (the source's
every type taken by the input), every required slot is wired, a stored declared input or
defaulted (W-7 as amended, option B, accepted by Johannes, 27 Oct), the reviews of an
annotation result proposed to content form one chain (threads.md, As built: fork continuation
and reruns), its declared inputs name inputs of the plan, and each outcome condition reads a
part of the kind it tests (W-22). An abstract Workflow is checked in every Workflow that binds
it, where its bound definitions are known.

A problem inside a nested version is reported at the draft's use that made the combination,
with where it is written in the message: each nested version passed its own rules alone."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from enum import StrEnum
from functools import cache
from importlib import resources
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.fitting import (
    ValueSource,
    default_of,
    definition_fits,
    offered_output,
    takes,
)
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_declarations import step_declarations, value_inputs
from dmw.content.process.definition_context import (
    DefinitionContext,
    DefinitionProblem,
    ResolvedItem,
    pinned,
    unresolved_message,
)
from dmw.content.process.flattening import (
    KEY_SEPARATOR,
    BindingSite,
    FlatStep,
    FlatTree,
    flatten_draft,
    tool_interface,
)
from dmw.content.process.graph.content_digests import content_digest
from dmw.content.process.step_responses import ChoiceResponse, ReviewOutputResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationDestination,
    AnnotationsOutput,
    HumanStepDefinition,
    OutputPartName,
    StepContent,
    StepDefinition,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.vocabulary_types import STEP_CLASS, WORKFLOW_CLASS
from dmw.content.process.workflow_outcomes import ChoiceMade
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    AbstractStepUse,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.declarations.step_declarations import StepDeclarations
    from dmw.content.process.workflows import DefinitionBinding


def workflow_problems(
    workflow: WorkflowContent, path: str, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    if not _placements_resolve(workflow, path, context, problems):
        return problems  # flattening needs every pin; each problem is reported where it is
    abstract = workflow.is_abstract
    try:
        tree = flatten_draft(
            workflow,
            context.read,
            maximum_depth=context.maximum_workflow_depth,
            leave_open=abstract,
        )
    except DmwError as error:
        site = error.details.get("site")
        found = (
            BindingSite(within=str(site["within"]), path=str(site["path"]))
            if isinstance(site, dict)
            else None
        )
        problems.append(_at_site(workflow, path, found, error.message))
        return problems
    rules = _TreeRules(workflow, path, context, tree)
    if content_digest(workflow) not in recorded_before_typed_wiring():
        problems.extend(rules.wiring_problems(own_only=abstract))
    problems.extend(rules.export_problems())
    problems.extend(rules.outcome_problems())
    if not abstract:
        problems.extend(rules.coverage_problems())
        problems.extend(rules.review_chain_problems())
        problems.extend(rules.declared_input_problems())
    return problems


TYPED_WIRING_BASELINE: Final = "typed_wiring_baseline.toml"


@cache
def recorded_before_typed_wiring() -> frozenset[str]:
    """The content digests of the Workflow versions recorded before the typed fit rule that
    it refuses (`typed_wiring_baseline.toml`): their wiring passed the rule of their commit
    (invariant 5) and a fresh install replays them, so the rule leaves it alone."""
    record = tomllib.loads(resources.files(__package__).joinpath(TYPED_WIRING_BASELINE).read_text())
    return frozenset(
        version["digest"] for entry in record["version"] for version in entry["versions"]
    )


def _placements_resolve(
    workflow: WorkflowContent,
    path: str,
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> bool:
    """The structural rules of each placement; whether every pin resolves to its kind."""
    resolved = True
    types = context.types()
    for index, use in enumerate(workflow.steps):
        use_path = f"{path}.steps.{index}"
        match use:
            case StepUse():
                resolved &= _step_use_problems(use, use_path, context, problems)
            case SubWorkflowUse():
                resolved &= _sub_workflow_use_problems(use, use_path, context, types, problems)
            case AbstractStepUse():
                problems.extend(
                    DefinitionProblem(
                        f"{use_path}.accepts.{position}",
                        f"'{accepted}' is no class of step or Workflow definitions.",
                    )
                    for position, accepted in enumerate(use.accepts)
                    if not (
                        types.is_a(accepted, STEP_CLASS) or types.is_a(accepted, WORKFLOW_CLASS)
                    )
                )
    return resolved


def _step_use_problems(
    use: StepUse, use_path: str, context: DefinitionContext, problems: list[DefinitionProblem]
) -> bool:
    resolved = pinned(use.step, f"{use_path}.step", ProjectItemKind.STEP, context, problems)
    if resolved is None or not isinstance(resolved.definition, StepContent):
        return False
    definition = resolved.definition.definition
    if isinstance(definition, TalkStepDefinition):
        problems.append(DefinitionProblem(f"{use_path}.step", _TALK_PLACED))
        return True
    slots = definition.slots()
    problems.extend(
        DefinitionProblem(f"{use_path}.input_bindings.{slot}", "The step has no such input.")
        for slot in use.input_bindings
        if slot not in slots
    )
    return True


_TALK_PLACED: Final = (
    "A talk step is offered by a review step (its response's 'talk'), not placed in a Workflow."
)


def _sub_workflow_use_problems(
    use: SubWorkflowUse,
    use_path: str,
    context: DefinitionContext,
    types: TypeModel,
    problems: list[DefinitionProblem],
) -> bool:
    """The nested version resolves, and its abstract steps are bound as B-1 to B-3 say."""
    resolved = pinned(
        use.workflow, f"{use_path}.workflow", ProjectItemKind.WORKFLOW, context, problems
    )
    if resolved is None or not isinstance(resolved.definition, WorkflowContent):
        return False
    if context.maximum_workflow_depth < 1:
        problems.append(
            DefinitionProblem(
                f"{use_path}.workflow",
                "Sub-workflows nest deeper than content.maximum_workflow_depth allows.",
            )
        )
        return False
    child = resolved.definition
    abstract = {step.key: step for step in child.steps if isinstance(step, AbstractStepUse)}
    bound = use.definitions or {}
    all_resolve = True
    for key, binding in bound.items():
        placed = abstract.get(key)
        if placed is None:
            problems.append(
                DefinitionProblem(
                    f"{use_path}.definitions.{key}",
                    f"'{child.name}' places no abstract step '{key}'.",
                )
            )
            continue
        all_resolve &= _binding_problems(
            binding,
            placed,
            f"{use_path}.definitions.{key}",
            context,
            types=types,
            problems=problems,
        )
    problems.extend(
        DefinitionProblem(
            f"{use_path}.definitions", f"Abstract step '{key}' of '{child.name}' is not bound."
        )
        for key, step in abstract.items()
        if step.required and key not in bound
    )
    return all_resolve


def _binding_problems(  # noqa: PLR0913 - one binding and what it is checked against
    binding: DefinitionBinding,
    placed: AbstractStepUse,
    binding_path: str,
    context: DefinitionContext,
    *,
    types: TypeModel,
    problems: list[DefinitionProblem],
) -> bool:
    """B-2 and B-3: the bound version resolves to a step or a Workflow of an accepted class,
    is no talk step, and leaves nothing abstract."""
    at = f"{binding_path}.definition"
    found = context.resolve(VersionRef.parse(binding.definition))
    if not isinstance(found, ResolvedItem):
        problems.append(DefinitionProblem(at, unresolved_message(found)))
        return False
    content = found.definition
    if not isinstance(content, StepContent | WorkflowContent):
        problems.append(
            DefinitionProblem(
                at, f"The reference names a {found.kind.value}, not a step or Workflow."
            )
        )
        return False
    if isinstance(content, StepContent) and isinstance(content.definition, TalkStepDefinition):
        problems.append(DefinitionProblem(at, _TALK_PLACED))
    elif isinstance(content, WorkflowContent) and content.is_abstract:
        problems.append(
            DefinitionProblem(at, f"'{content.name}' leaves a required step abstract itself.")
        )
    elif not definition_fits(content, placed.accepts, types):
        accepted = ", ".join(placed.accepts)
        problems.append(
            DefinitionProblem(at, f"'{placed.key}' accepts only definitions of: {accepted}.")
        )
    return True


@dataclass(slots=True)
class _TreeRules:
    """The rules read on the flattened draft."""

    workflow: WorkflowContent
    path: str
    context: DefinitionContext
    tree: FlatTree
    _declarations: dict[str, StepDeclarations | None] = field(default_factory=dict)

    def declarations(self, step: FlatStep) -> StepDeclarations | None:
        """The step's declarations; `None` while its tool does not resolve, so its inputs
        and outputs are unknown and its own problem is reported where its tool is pinned, or
        when a slot accepts more kinds than a declaration may list, so it can't be typed."""
        if step.key not in self._declarations:
            definition = step.definition
            tool = None
            if isinstance(definition, ToolStepDefinition):
                tool = tool_interface(definition, self.context.read, self.context.catalogue)
            found: StepDeclarations | None = None
            if tool is not None or not isinstance(definition, ToolStepDefinition):
                try:
                    found = step_declarations(definition, tool)
                except ValidationError:
                    found = None
            self._declarations[step.key] = found
        return self._declarations[step.key]

    def wiring_problems(self, *, own_only: bool) -> Iterator[DefinitionProblem]:
        """Every flat wire fits by D7 (ADR-0043 D6); `own_only`, only the draft's own."""
        types = self.context.types()
        for step in self.tree.steps:
            for name, (source_key, part) in step.input_bindings.items():
                site = step.binding_sites.get(name)
                if source_key == FORK_POINT_STEP or (own_only and site is not None and site.within):
                    continue  # what the fork point holds is known only when a Thread is forked
                problem = self._wire_problem(step, name, source_key, part, types)
                if problem is not None:
                    yield _at_site(self.workflow, self.path, site, problem, ".part")

    def _wire_problem(
        self, step: FlatStep, name: str, source_key: str, part: str, types: TypeModel
    ) -> str | None:
        source = self.tree.step(source_key)
        produced = self.declarations(source) if source is not None else None
        if produced is None:
            return None
        output = next((item for item in produced.outputs if item.name == part), None)
        if output is None:
            return f"Step '{source_key}' has no output part '{part}'."
        taking = self.declarations(step)
        if taking is None:
            return None
        wanted = next((item for item in taking.inputs if item.name == name), None)
        if wanted is None or takes(offered_output(output.produces), wanted, types):
            return None
        given = ", ".join(reference.type for reference in output.produces)
        return (
            f"Input '{name}' of '{step.key}' does not take every type part '{part}' of "
            f"'{source_key}' may give ({given})."
        )

    def export_problems(self) -> Iterator[DefinitionProblem]:
        """Each export names an existing part of a placed step; a sub-workflow's export is
        checked as its use is flattened."""
        placed = {use.key for use in self.workflow.steps if isinstance(use, StepUse)}
        for name, export in self.workflow.exports.items():
            exported = self.tree.exports.get(name)
            source = self.tree.step(exported[0]) if exported is not None else None
            if export.from_step not in placed or source is None:
                continue
            declarations = self.declarations(source)
            if declarations is not None and all(
                o.name != export.part for o in declarations.outputs
            ):
                yield DefinitionProblem(
                    f"{self.path}.exports.{name}.part",
                    f"Step '{export.from_step}' has no part '{export.part}'.",
                )

    def outcome_problems(self) -> Iterator[DefinitionProblem]:
        """Each outcome condition reads a part of the kind it tests (W-22): only check
        reports, only change sets, or a person step's choice among its options."""
        types = self.context.types()
        for index, outcome in enumerate(self.tree.resolved_outcomes or ()):
            condition = outcome.condition
            at = f"{self.path}.outcome_conditions.{index}"
            step = self.tree.step(outcome.step)
            declarations = self.declarations(step) if step is not None else None
            if step is None or declarations is None:
                continue
            if isinstance(condition, ChoiceMade):
                yield from _choice_problems(condition, step.definition, outcome.part, at)
                continue
            wanted = _CONDITION_TYPES[condition.kind]
            output = next((o for o in declarations.outputs if o.name == outcome.part), None)
            if output is None or not all(
                types.is_a(given.type, wanted.type) for given in output.produces
            ):
                yield DefinitionProblem(
                    f"{at}.part",
                    f"Step '{condition.step}' has no {_CONDITION_KINDS[condition.kind].value} "
                    f"part '{condition.part}'.",
                )

    def coverage_problems(self) -> Iterator[DefinitionProblem]:
        """Every required slot of the plan is wired, a stored declared input of the draft or
        of a Workflow around it, or defaulted (W-7 B, ADR-0043 D6)."""
        exposed = self._stored_destinations()
        for step in self.tree.steps:
            fills = input_fills(step.key, step.input_bindings, step.definition, exposed)
            slots = step.definition.slots()
            for slot, fill in fills.items():
                if fill is InputFill.MISSING and slots[slot].required:
                    yield self._at_step(step, f"Required input '{slot}' is not bound.")

    def _stored_destinations(self) -> frozenset[str]:
        found = {declaration.destination for declaration in self.workflow.declared_inputs or ()}
        for key, reference in self.tree.sub_workflows.items():
            nested = self.context.read(reference)
            if isinstance(nested, WorkflowContent):
                found.update(
                    f"{key}{KEY_SEPARATOR}{declaration.destination}"
                    for declaration in nested.declared_inputs or ()
                )
        return frozenset(found)

    def _at_step(self, step: FlatStep, message: str) -> DefinitionProblem:
        """At the draft's own step use, or at the use of the Workflow around it."""
        top = step.key.split(KEY_SEPARATOR, 1)[0]
        index = next(i for i, use in enumerate(self.workflow.steps) if use.key == top)
        if not step.enclosing:
            return DefinitionProblem(f"{self.path}.steps.{index}.input_bindings", message)
        return DefinitionProblem(f"{self.path}.steps.{index}.workflow", f"'{step.key}': {message}")

    def review_chain_problems(self) -> Iterator[DefinitionProblem]:
        """An agent step's annotations proposed to content are proposed by the last review of
        the chain over its `result`: each review bound to the one before's `result`. Two
        reviews of the same result branch the chain, and no rule says which branch proposes,
        so the definition is refused until one is agreed (Sol review, design limit 2; built
        provisionally, awaiting acceptance). Read on the flat plan, so a review an abstract
        step places is in the chain."""
        reviewers: dict[tuple[str, str], list[tuple[str, BindingSite | None]]] = {}
        proposing: list[str] = []
        for step in self.tree.steps:
            definition = step.definition
            if (
                isinstance(definition, AgentStepDefinition)
                and isinstance(definition.output, AnnotationsOutput)
                and definition.output.destination is AnnotationDestination.CONTENT_CHANGE_SET
            ):
                proposing.append(step.key)
            if isinstance(definition, HumanStepDefinition) and isinstance(
                definition.response, ReviewOutputResponse
            ):
                name = definition.response.input
                bound = step.input_bindings.get(name)
                if bound is not None:
                    reviewers.setdefault(bound, []).append((step.key, step.binding_sites.get(name)))
        for agent in proposing:
            reviewed = agent
            # A binding names an earlier step only, so the walk ends.
            while chain := reviewers.get((reviewed, OutputPartName.RESULT.value)):
                if len(chain) > 1:
                    first, (second, site) = chain[0][0], chain[1]
                    yield _at_site(
                        self.workflow,
                        self.path,
                        site,
                        f"Steps '{first}' and '{second}' both review the result of "
                        f"'{reviewed}', whose annotations are proposed to project content. "
                        "Its reviews must form one chain, each reviewing the one before.",
                    )
                    break
                reviewed = chain[0][0]

    def declared_input_problems(self) -> Iterator[DefinitionProblem]:
        """Each of the draft's stored declared inputs fills an input of a step of the plan."""
        for index, declaration in enumerate(self.workflow.declared_inputs or ()):
            step = self.tree.step(declaration.destination_step)
            declarations = self.declarations(step) if step is not None else None
            if step is not None and declarations is None:
                continue
            if declarations is None or all(
                item.name != declaration.destination_input for item in declarations.inputs
            ):
                yield DefinitionProblem(
                    f"{self.path}.declared_inputs.{index}.destination",
                    f"No step of the Workflow has the input '{declaration.destination}'.",
                )


def _choice_problems(
    condition: ChoiceMade, definition: StepDefinition, part: str, at: str
) -> Iterator[DefinitionProblem]:
    # Only a choice response lists its options; the fixed ones of a decision are its owner's
    # (module D's accept or reject, module B's review decisions).
    response = definition.response if isinstance(definition, HumanStepDefinition) else None
    options = (
        {option.key for option in response.options}
        if isinstance(response, ChoiceResponse)
        else set()
    )
    parts = definition.output_part_kinds()
    if part != OutputPartName.CHOICE.value or ValueKind.CHOICE not in parts.get(part, frozenset()):
        yield DefinitionProblem(at, f"Step '{condition.step}' asks no choice.")
    elif options and condition.choice not in options:
        yield DefinitionProblem(
            f"{at}.choice", f"Step '{condition.step}' offers no choice '{condition.choice}'."
        )


_CONDITION_KINDS: Final = {
    "check_passes": ValueKind.CHECK_REPORT,
    "change_set_merged": ValueKind.CHANGE_SET,
}
_CONDITION_TYPES: Final = {
    kind: TypeRef.of_stored(value) for kind, value in _CONDITION_KINDS.items()
}


def _at_site(
    workflow: WorkflowContent, path: str, site: BindingSite | None, message: str, suffix: str = ""
) -> DefinitionProblem:
    """A problem where its wire is written: in the draft's own file there; in a nested version,
    at the draft's use that made the combination, with the inner site in the message."""
    if site is None:
        return DefinitionProblem(f"{path}.steps", message)
    if not site.within:
        return DefinitionProblem(f"{path}.{site.path}{suffix}", message)
    top = site.within.split(KEY_SEPARATOR, 1)[0]
    index = next((i for i, use in enumerate(workflow.steps) if use.key == top), None)
    if index is None:  # pragma: no cover - every nested site is inside a use of the draft
        return DefinitionProblem(f"{path}.steps", message)
    return DefinitionProblem(
        f"{path}.steps.{index}.workflow", f"In '{site.within}' at {site.path}: {message}"
    )


class InputFill(StrEnum):
    """What fills a step use's input slot in its Workflow, before anything runs: what the
    editor's ports say (F102 CP-04)."""

    STEP_OUTPUT = "step_output"
    FORK_POINT = "fork_point"
    WORKFLOW_INPUT = "workflow_input"
    DEFAULT = "default"
    MISSING = "missing"


def slot_fills(
    use: StepUse, definition: StepDefinition, exposed: frozenset[str]
) -> dict[str, InputFill]:
    """What fills each slot of a step use; `exposed` holds the Workflow inputs'
    destinations (`input_fills`)."""
    wires = {
        slot: (binding.from_step, binding.part) for slot, binding in use.input_bindings.items()
    }
    return input_fills(use.key, wires, definition, exposed)


def input_fills(
    key: str,
    wires: Mapping[str, tuple[str, str]],
    definition: StepDefinition,
    exposed: frozenset[str],
) -> dict[str, InputFill]:
    """What fills each slot of the step at `key`: a wire fills its slot, an earlier step's
    part or the fork point's; a declared input fills it as a wire does, and each run gives the
    value; a default fills a slot that takes a value, as the planner reads one (`default_of`,
    WD-1+3 D-7). A slot only a ranking reads takes an entry, so no default fills it."""
    takes_values = value_inputs(definition)
    defaulted = frozenset(
        declaration.name
        for declaration in definition.declared_inputs or ()
        if declaration.name in takes_values
        and default_of(None, declaration.default)[0] is not ValueSource.MISSING
    )

    def fill(slot: str) -> InputFill:
        source = wires.get(slot)
        if source is not None:
            return InputFill.FORK_POINT if source[0] == FORK_POINT_STEP else InputFill.STEP_OUTPUT
        if f"{key}{DESTINATION_SEPARATOR}{slot}" in exposed:
            return InputFill.WORKFLOW_INPUT
        return InputFill.DEFAULT if slot in defaulted else InputFill.MISSING

    return {slot: fill(slot) for slot in sorted(definition.slots())}
