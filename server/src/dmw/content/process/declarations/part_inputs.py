"""The step input whose content an agent step's selector part shows (#231): the subject's
binding for the text of the entries a Thread works on, and the ranking's input for the few-shot
examples a ranking names. A person sees each such part under its input's card, once; what the
part reads stays the selector's. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.declarations.step_declarations import (
    SUBJECT_INPUT,
    InputTarget,
    binding_of,
    input_target,
    step_declarations,
)
from dmw.content.process.selectors import (
    FewShotExamplesSelector,
    RankedExamples,
    SubjectTextSelector,
)
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import AgentStepDefinition

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.step_inputs import PlaceholderSource
    from dmw.content.process.steps import StepDefinition


def ranking_input(source: PlaceholderSource) -> str | None:
    """The slot whose ranking picks a selector's few-shot examples; `None` for any other source."""
    selector = source.selector if isinstance(source, SelectorSource) else None
    examples = selector.examples if isinstance(selector, FewShotExamplesSelector) else None
    return examples.input if isinstance(examples, RankedExamples) else None


def selector_inputs(
    definition: StepDefinition, types: TypeModel | None = None
) -> Mapping[str, str]:
    """By placeholder, the step input a selector part shows the content of, among the step's
    effective inputs (its stored declarations, or those derived): the subject binding the
    planner fills by `types`, the Run's pinned type model, whatever its name, and a ranking's
    declared input."""
    if not isinstance(definition, AgentStepDefinition):
        return {}
    inputs = step_declarations(definition, None).inputs
    subject = next(
        (
            found.name
            for found in inputs
            if input_target(definition, found, types) is InputTarget.BINDING
            and binding_of(found, types) == SUBJECT_INPUT
        ),
        None,
    )
    names = {found.name for found in inputs}
    shown: dict[str, str] = {}
    for name, source in definition.placeholders.items():
        selector = source.selector if isinstance(source, SelectorSource) else None
        if isinstance(selector, SubjectTextSelector) and subject is not None:
            shown[name] = subject
        elif (ranking := ranking_input(source)) is not None and ranking in names:
            shown[name] = ranking
    return shown
