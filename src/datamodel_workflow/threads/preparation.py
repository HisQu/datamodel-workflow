"""Resolve frozen continuation instructions and explicitly selected preparation inputs."""

from collections.abc import Mapping

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.steps.models import StepResult
from .pipeline import ContinuedBody, ContinuationContext, MessageBody, RecipeThread


def external_input_aliases[T](values: Mapping[str, T]) -> dict[str, T]:
    """Canonicalize one source before applying precedence across sources."""
    normalized = {}
    for alias, value in values.items():
        canonical = "external." + alias.removeprefix("external.")
        if canonical in normalized:
            raise InvalidRequest(
                "Input source repeats an external alias",
                code="pipeline.external_input_alias_duplicate",
            )
        normalized[canonical] = value
    return normalized


def preparation_context(
    thread: RecipeThread,
    bound_inputs: Mapping[str, StepResult],
    input_references: Mapping[str, ArtifactRef],
    *,
    intent: str | None,
) -> ContinuationContext:
    inherited_intent = thread.intent
    inherited_references: dict[str, ArtifactRef] = {}
    carried = ContinuationContext(intent=inherited_intent)
    for index in range(len(thread.items) - 1, -1, -1):
        item = thread.items[index]
        if isinstance(item.body, ContinuedBody) and item.body.context is not None:
            carried = item.body.context
            inherited_references = item.body.context.input_references
            inherited_intent = "\n\n".join(
                [
                    item.body.context.intent,
                    *(
                        later.body.text
                        for later in thread.items[index + 1 :]
                        if isinstance(later.body, MessageBody)
                    ),
                ]
            )
            break
    references = {
        **external_input_aliases(inherited_references),
        **external_input_aliases(
            {alias: result.reference for alias, result in bound_inputs.items()}
        ),
        **external_input_aliases(input_references),
    }
    return ContinuationContext(
        intent=inherited_intent if intent is None else intent,
        input_references=references,
        results=carried.results,
        reports=carried.reports,
        decisions=carried.decisions,
    )
