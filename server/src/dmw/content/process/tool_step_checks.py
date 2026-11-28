"""Cross-item rules of a tool step (processes.md P-1 to P-3, P-6, P-7, Q-43).

- The tool resolves: a pinned `tool` item version, or a built-in tool the catalogue has.
- Its inputs are the tool's: no unknown input, every required one fed. A selector feeds
  an input only if it renders a value of a kind the input accepts; a slot only if every
  kind it accepts is one the input accepts.
- Its parameters are declared by the tool and fit their declarations; a parameter
  without a default has a value.
- What it proposes is an output of kind `item`, `annotations` or `corpus_import`; content
  annotations are always proposed, into a change set (`OUTPUT_DESTINATIONS`), as an
  artifact; a corpus import always into the Thread's corpus, and nothing else is.
- A `change_set` output is never proposed: it is a staged revision of a change set the step
  is given, which DMW commits there (`staged_change_sets.py`), so the tool takes one.
- Its limits stay below the tool's own; its requirements name known capabilities.

Whether the tool is reviewed is not a definition rule: a change set may propose a tool and
the step that runs it together. The runner refuses an unreviewed tool (P-5).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_context import (
    DefinitionContext,
    DefinitionProblem,
    pinned,
    requirement_path_problems,
)
from dmw.content.process.definition_values import FloatingItemSelector, PinnedItemSelector
from dmw.content.process.selectors import FewShotExamplesSelector, RankedExamples, SelectorKind
from dmw.content.process.step_inputs import InputSource, SelectorSource
from dmw.content.process.tool_parameters import parameter_value_problem
from dmw.content.process.tool_steps import (
    PROPOSED_CHANGE_SET_PART,
    BuiltinToolRef,
    CorpusProposalTarget,
)
from dmw.content.process.tools import ToolContent
from dmw.content.process.value_kinds import OUTPUT_DESTINATIONS, OutputDestination, ValueKind
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.process.selectors import Selector
    from dmw.content.process.tool_steps import ToolStepDefinition
    from dmw.content.process.tools import ToolInterface

type SelectorChecker = Callable[[Selector, str], list[DefinitionProblem]]

_PROPOSABLE_OUTPUT_KINDS = frozenset(
    {ValueKind.ITEM, ValueKind.ANNOTATIONS, ValueKind.CORPUS_IMPORT}
)
_MUST_BE_PROPOSED: Final = {
    OutputDestination.CONTENT_CHANGE_SET: "holds content annotations, which go into a change "
    "set (Q-43)",
    OutputDestination.CORPUS_CHANGE_SET: "holds a corpus import, which goes into a change set "
    "of the Thread's corpus (Q-30)",
}


def tool_step_problems(
    step: ToolStepDefinition,
    path: str,
    context: DefinitionContext,
    selector_problems: SelectorChecker,
) -> list[DefinitionProblem]:
    problems = requirement_path_problems(step.requirements, f"{path}.requirements", context)
    interface = _interface(step, path, context, problems)
    for name, source in step.inputs.items():
        if isinstance(source, SelectorSource):
            problems.extend(selector_problems(source.selector, f"{path}.inputs.{name}.selector"))
    if interface is None:
        return problems
    problems.extend(_input_problems(step, path, interface, context))
    problems.extend(_parameter_problems(step, path, interface))
    problems.extend(_output_problems(step, path, interface, context))
    problems.extend(_limit_problems(step, path, interface))
    return problems


def _interface(
    step: ToolStepDefinition,
    path: str,
    context: DefinitionContext,
    problems: list[DefinitionProblem],
) -> ToolInterface | None:
    reference = step.tool_reference
    if isinstance(reference, BuiltinToolRef):
        interface = context.catalogue.builtin_tool(reference)
        if interface is None:
            problems.append(DefinitionProblem(f"{path}.tool", f"No built-in tool '{reference}'."))
        return interface
    resolved = pinned(step.tool, f"{path}.tool", ProjectItemKind.TOOL, context, problems)
    if resolved is None or not isinstance(resolved.definition, ToolContent):
        return None
    return resolved.definition.interface()


def _input_problems(
    step: ToolStepDefinition, path: str, interface: ToolInterface, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems = [
        DefinitionProblem(f"{path}.inputs.{name}", "The tool has no such input.")
        for name in sorted(set(step.inputs) - set(interface.inputs))
    ]
    problems.extend(
        DefinitionProblem(f"{path}.inputs", f"The tool's required input '{name}' has no source.")
        for name, declared in sorted(interface.inputs.items())
        if declared.required and name not in step.inputs
    )
    for name, source in step.inputs.items():
        declared_input = interface.inputs.get(name)
        if declared_input is None:
            continue
        accepts = frozenset(declared_input.accepts)
        if isinstance(source, SelectorSource):
            selector = source.selector
            rendered = context.catalogue.selector_value_kind(
                SelectorKind(selector.kind), selector.version
            )
            if rendered is None:
                problems.append(
                    DefinitionProblem(
                        f"{path}.inputs.{name}.selector",
                        f"Selector '{selector.kind}' version {selector.version} renders no value.",
                    )
                )
            elif rendered not in accepts:
                problems.append(
                    DefinitionProblem(
                        f"{path}.inputs.{name}.selector",
                        f"The selector renders '{rendered}', which the input does not accept.",
                    )
                )
            if isinstance(selector, FewShotExamplesSelector) and isinstance(
                selector.examples, RankedExamples
            ):
                problems.append(
                    DefinitionProblem(
                        f"{path}.inputs.{name}.selector.examples",
                        "A ranking feeds few-shot examples to agent steps only; bind the "
                        "ranking to the tool's input instead.",
                    )
                )
        elif isinstance(source, InputSource):
            slot = step.input_slots[source.input]
            if not frozenset(slot.accepts) <= accepts:
                problems.append(
                    DefinitionProblem(
                        f"{path}.input_slots.{source.input}.accepts",
                        f"The slot accepts kinds tool input '{name}' does not.",
                    )
                )
    return problems


def _parameter_problems(
    step: ToolStepDefinition, path: str, interface: ToolInterface
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    for name, value in step.parameters.items():
        declared = interface.parameters.get(name)
        if declared is None:
            problems.append(
                DefinitionProblem(f"{path}.parameters.{name}", "The tool has no such parameter.")
            )
            continue
        problem = parameter_value_problem(declared, value)
        if problem is not None:
            problems.append(DefinitionProblem(f"{path}.parameters.{name}", problem))
    problems.extend(
        DefinitionProblem(
            f"{path}.parameters", f"Parameter '{name}' has no default, so it needs a value."
        )
        for name, declared in sorted(interface.parameters.items())
        if declared.default is None and name not in step.parameters
    )
    return problems


def _revision_problems(path: str, interface: ToolInterface) -> list[DefinitionProblem]:
    """A `change_set` output revises a change set the step is given, so the tool takes one,
    unless the tool opens its own (`ToolInterface.opens_change_set`)."""
    if interface.opens_change_set or any(
        ValueKind.CHANGE_SET in given.accepts for given in interface.inputs.values()
    ):
        return []
    return [
        DefinitionProblem(
            f"{path}.tool",
            f"Output '{name}' revises a change set the step is given: the tool needs a "
            "'change_set' input.",
        )
        for name, kind in sorted(interface.outputs.items())
        if kind is ValueKind.CHANGE_SET
    ]


def _output_problems(
    step: ToolStepDefinition, path: str, interface: ToolInterface, context: DefinitionContext
) -> list[DefinitionProblem]:
    problems: list[DefinitionProblem] = []
    proposed = step.propose.output if step.propose is not None else None
    if step.propose is not None and PROPOSED_CHANGE_SET_PART in interface.outputs:
        problems.append(
            DefinitionProblem(
                f"{path}.propose",
                f"The tool has an output '{PROPOSED_CHANGE_SET_PART}', the part a proposal fills.",
            )
        )
    problems.extend(_revision_problems(path, interface))
    for name, kind in sorted(interface.outputs.items()):
        reason = (
            None
            if kind is ValueKind.CHANGE_SET
            else _MUST_BE_PROPOSED.get(OUTPUT_DESTINATIONS[kind])
        )
        if reason is not None and name != proposed:
            problems.append(
                DefinitionProblem(f"{path}.propose", f"Output '{name}' {reason}: propose it.")
            )
    if step.propose is None:
        return problems
    propose_path = f"{path}.propose"
    output_kind = interface.outputs.get(step.propose.output)
    target = step.propose.target
    if output_kind is None:
        problems.append(DefinitionProblem(f"{propose_path}.output", "The tool has no such output."))
    elif output_kind not in _PROPOSABLE_OUTPUT_KINDS:
        problems.append(
            DefinitionProblem(
                f"{propose_path}.output",
                f"A '{output_kind}' output cannot be proposed; an 'item', 'annotations' or "
                "'corpus_import' can.",
            )
        )
    elif (output_kind is ValueKind.CORPUS_IMPORT) != isinstance(target, CorpusProposalTarget):
        problems.append(
            DefinitionProblem(
                f"{propose_path}.as.kind",
                "A corpus import is proposed into the bound corpus, and only a corpus import is.",
            )
        )
    elif output_kind is ValueKind.ANNOTATIONS and target.kind is not ProjectItemKind.ARTIFACT:
        problems.append(
            DefinitionProblem(
                f"{propose_path}.as.kind", "Content annotations are proposed as an artifact."
            )
        )
    if isinstance(target, CorpusProposalTarget):
        return problems
    if isinstance(target.item, PinnedItemSelector):
        pinned(
            target.item.version, f"{propose_path}.as.item.version", target.kind, context, problems
        )
    elif isinstance(target.item, FloatingItemSelector) and context.floating_target_missing(
        target.kind, target.item.item_id
    ):
        problems.append(
            DefinitionProblem(
                f"{propose_path}.as.item", f"No {target.kind.value} has this item ID."
            )
        )
    return problems


def _limit_problems(
    step: ToolStepDefinition, path: str, interface: ToolInterface
) -> list[DefinitionProblem]:
    own = interface.limits
    if step.limits is None or own is None:
        return []
    pairs = (
        ("timeout_seconds", step.limits.timeout_seconds, own.timeout_seconds),
        ("memory_megabytes", step.limits.memory_megabytes, own.memory_megabytes),
        ("output_megabytes", step.limits.output_megabytes, own.output_megabytes),
    )
    return [
        DefinitionProblem(
            f"{path}.limits.{name}", f"A step may only lower the tool's limit of {maximum}."
        )
        for name, value, maximum in pairs
        if value is not None and value > maximum
    ]
