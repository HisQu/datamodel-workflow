"""Input edges derived only from a verified frozen checkpoint prefix."""

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import DocumentRef
from .models import RecordedRun, Recipe


class LineageNode(FrozenModel):
    binding: str
    reference: ArtifactRef
    inputs: dict[str, str]


class ResultLineage(FrozenModel):
    result: ArtifactRef
    run_id: str
    input_sha256: str
    recipe_sha256: str
    recipe: Recipe
    documents: tuple[DocumentRef, ...]
    nodes: tuple[LineageNode, ...]


def result_lineage(recorded: RecordedRun) -> ResultLineage:
    """The caller verifies and authorizes the recorded prefix and external inputs."""
    prepared = recorded.prepared
    nodes = {
        alias: LineageNode(binding=alias, reference=result.reference, inputs={})
        for alias, result in prepared.bound_inputs.items()
    }
    for checkpoint in recorded.checkpoints:
        if checkpoint.result is not None:
            step = prepared.steps[checkpoint.ordinal]
            nodes[step.id] = LineageNode(
                binding=step.id,
                reference=checkpoint.result.reference,
                inputs=step.inputs,
            )
    target = recorded.checkpoints[-1].step_id
    pending = [target]
    selected: set[str] = set()
    while pending:
        binding = pending.pop()
        if binding not in selected:
            selected.add(binding)
            pending.extend(nodes[binding].inputs.values())
    return ResultLineage(
        result=nodes[target].reference,
        run_id=prepared.run_id,
        input_sha256=prepared.input_sha256,
        recipe_sha256=prepared.recipe_sha256,
        recipe=prepared.recipe,
        documents=tuple(source.document for source in prepared.documents),
        nodes=tuple(node for key, node in nodes.items() if key in selected),
    )
