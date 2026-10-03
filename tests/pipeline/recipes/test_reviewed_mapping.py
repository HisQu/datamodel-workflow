"""Reviewed tabular mapping uses the ordinary extraction and replay contracts."""

import json
from dataclasses import replace

import pytest
from rdflib import Literal
from rdflib.namespace import DCTERMS, PROV

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.content_hash import canonical_json
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.generation.prompts import PromptMessage
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    proposal_revision,
)
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds import extract, map as mapping
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from tests.pipeline.fixtures import (
    EX,
    SOURCE,
    accept_result,
    model_response,
    ontology_context,
    prepared,
    scripted_service,
)


def tabular_source(*, value="Alice", revision="import:1"):
    record = parse_import_bytes(
        f"id,name\nrow-1,{value}\n".encode(),
        ImportRecipe(version=1, format="csv", id_field="id", text_fields=("name",)),
        ImportLimits(),
    ).records[0]
    text = "\n".join(record.sections)
    reference = document_reference(
        project_id="project",
        corpus_id="tabular",
        document_id=record.document_id,
        revision=revision,
        text=text,
    )
    return SourceDocument(
        source_id=record.document_id,
        document=reference,
        text=text,
        segments=(
            segment_reference(
                document=reference,
                segment_id="header",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )


def mapping_recipe(*, revision="1", predicate=EX + "name", rationale="Name column"):
    return MappingRecipe(
        recipe_id="tabular-person",
        revision=revision,
        subject_namespace=EX + "record/",
        class_iri=EX + "Person",
        class_evidence_segment_id="header",
        class_rationale="Reviewed row records a person, rather than a place.",
        fields=(
            MappingField(
                segment_id="header", predicate_iri=predicate, rationale=rationale
            ),
        ),
    )


async def mapping_preparation(recipe, document=None, *, model=None, review=False):
    recipe_bytes = recipe.model_dump_json().encode()
    pinned = PinnedSource(
        repository=SOURCE.repository,
        commit_sha=SOURCE.commit_sha,
        path="mapping.json",
        content=recipe_bytes,
        expected_blob_sha=git_blob_sha(recipe_bytes),
    )
    frozen_mapping = MappingRecipe.model_validate_json(pinned.content)
    extraction = bundled_recipe("extraction", SOURCE)
    mapped = extraction.model_copy(
        update={
            "id": "tabular-mapping",
            "steps": (
                extraction.steps[0].model_copy(
                    update={"kind": "map", "messages": (), "feedback": (), "finish": ()}
                ),
                extraction.steps[1],
                *(
                    (
                        RecipeStep(
                            id="review", kind="review", inputs={"target": "extract"}
                        ),
                    )
                    if review
                    else ()
                ),
                extraction.steps[-1].model_copy(
                    update={
                        "inputs": {
                            **extraction.steps[-1].inputs,
                            **({"review": "review"} if review else {}),
                        }
                    }
                ),
            ),
        }
    )
    return await prepared(
        REGISTRY,
        name="extraction",
        recipe=mapped,
        documents=(document or tabular_source(),),
        bound_inputs={
            "external.model": model
            or REGISTRY.codec("model").encode(
                "model",
                ModelProposal.model_validate_json(
                    json.dumps(model_response())
                ).model_copy(update={"queries": ()}),
                StageReport(valid=True),
            )
        },
        extra_context={
            "mapping": frozen_mapping,
            "policy": EvidenceRequirements(interpretation_allowed=True),
        },
    )


@pytest.mark.asyncio
async def test_ambiguous_row_discussion_review_and_revised_mapping_share_extraction_path():
    document = tabular_source()
    discussion = Recipe(
        id="mapping-discussion",
        source=SOURCE,
        steps=(
            RecipeStep(
                id="plan",
                kind="plan",
                messages=(
                    PromptMessage(
                        role="user",
                        template="Does this name column identify a person or a place? {sources}",
                    ),
                ),
            ),
            RecipeStep(
                id="model",
                kind="model",
                inputs={"plan": "plan"},
                messages=(
                    PromptMessage(
                        role="user",
                        template="Resolve this plan against exact source: {input.plan} {sources}",
                    ),
                ),
            ),
            RecipeStep(id="review", kind="review", inputs={"target": "model"}),
        ),
    )
    plan_payload = {
        "summary": "The row is ambiguous without the column interpretation.",
        "questions": [
            {
                "id": "q1",
                "question": "Does this row name a person?",
                "rationale": "Distinguish a person's name from a place name before mapping.",
            }
        ],
    }
    model_payload = model_response()
    model_payload["evidence"][0]["source_id"] = document.source_id
    revision = proposal_revision(
        PlanProposal.model_validate_json(json.dumps(plan_payload)),
        ModelProposal.model_validate_json(json.dumps(model_payload)),
    )
    context = ontology_context()
    context = context.model_copy(
        update={
            "base": replace(
                context.base,
                current_sample_expectations={
                    f"proposal:{revision}:q1": ExpectedAnswer("review:1", ask=True)
                },
            )
        }
    )
    value = await prepared(
        REGISTRY,
        name="extraction",
        recipe=discussion,
        documents=(document,),
        context=context,
    )
    checkpoints = []

    async def save(checkpoint):
        checkpoints.append(checkpoint)

    async with scripted_service([plan_payload, model_payload]) as service:
        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(run_bounded),
            save,
            origin=lambda step, sha256: SavedArtifactOrigin(
                thread_id="mapping-discussion",
                attempt_id=value.run_id,
                item_id=f"{value.run_id}:{step.id}",
                stage_id=step.id,
                sha256=sha256,
            ),
        )
        paused = await run(value, ports)
        assert paused.status == "paused" and paused.pending_step_id == "review"
        assert paused.checkpoints[0].result is not None
        assert paused.checkpoints[0].result.reference.kind == "plan"
        reviewed = await run(
            value,
            ports,
            resume=paused.checkpoints,
            human_inputs={
                "review": HumanInput(
                    step_id="review",
                    actor_id="owner",
                    reason="Checked the original column: it names a person.",
                    payload={"decision": "accept"},
                )
            },
        )
    decision = reviewed.checkpoints[-1].result
    assert reviewed.status == "complete"
    assert decision is not None
    reviewed_model = paused.checkpoints[1].result
    assert reviewed_model is not None
    assert reviewed_model.reference.origin is not None
    assert decision.payload["target"] == reviewed_model.reference.model_dump(
        mode="json"
    )
    assert decision.payload["actor_id"] == "owner"
    assert decision.reference.kind == "decision"
    original = mapping_recipe(predicate=EX + "placeName")
    revised = mapping_recipe(revision="2", rationale=decision.payload["reason"])
    assert original.sha256 != revised.sha256
    accepted = []

    async def accept(target, actor, operation):
        accepted.append(target.reference)
        return await accept_result(target, actor, operation)

    async with scripted_service([]) as service:
        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(run_bounded, accept=accept),
            save,
        )
        invalid = await run(
            await mapping_preparation(original, document, model=reviewed_model), ports
        )
        assert invalid.status == "invalid" and not accepted
        mapped = await mapping_preparation(
            revised, document, model=reviewed_model, review=True
        )
        # Only the proposal producer changes: verification and acceptance are identical.
        assert mapped.recipe.steps[1] == bundled_recipe("extraction", SOURCE).steps[1]
        assert mapped.bound_inputs["external.model"] == reviewed_model
        assert mapping.SPEC.output is extract.SPEC.output
        assert mapping.SPEC.check is extract.SPEC.check
        checked = await run(mapped, ports)
        assert checked.status == "paused" and checked.pending_step_id == "review", [
            item.report for item in checked.checkpoints
        ]
        assert checked.checkpoints[0].result is not None
        assert checked.checkpoints[1].result is not None
        assert checked.checkpoints[0].result.reference.kind == "extraction"
        assert checked.checkpoints[1].result.payload["status"] == "passed"
        proposal = ExtractionProposal.model_validate_json(
            json.dumps(checked.checkpoints[0].result.payload)
        )
        assert revised.sha256 in proposal.summary
        assert proposal.evidence[1].quote == document.text
        completed = await run(
            mapped,
            ports,
            resume=checked.checkpoints,
            human_inputs={
                "review": HumanInput(
                    step_id="review",
                    actor_id="owner",
                    reason=f"Reviewed recipe {revised.sha256} against the original field and modelling CQ.",
                    payload={"decision": "accept"},
                ),
                "accept": HumanInput(
                    step_id="accept",
                    actor_id="owner",
                    reason="Reviewed mapped fields and checks",
                    payload={"operation_id": "tabular-accept"},
                ),
            },
        )
        replay = await run(mapped, ports, resume=completed.checkpoints)
    mapping_review = completed.checkpoints[2].result
    assert mapping_review is not None
    assert mapping_review.payload["target"] == checked.checkpoints[
        0
    ].result.reference.model_dump(mode="json")
    assert revised.sha256 in str(mapping_review.payload["reason"])
    discussion_graph = build_provenance(
        value, reviewed.checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    mapping_graph = build_provenance(
        mapped, completed.checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    model_entity = next(
        discussion_graph.subjects(
            DCTERMS.description,
            Literal(canonical_json(reviewed_model.reference.model_dump(mode="json"))),
        )
    )
    plan_entity = next(
        discussion_graph.subjects(
            DCTERMS.description,
            Literal(
                canonical_json(
                    paused.checkpoints[0].result.reference.model_dump(mode="json")
                )
            ),
        )
    )
    mapped_entity = next(
        mapping_graph.subjects(
            DCTERMS.description,
            Literal(
                canonical_json(
                    checked.checkpoints[0].result.reference.model_dump(mode="json")
                )
            ),
        )
    )
    assert (model_entity, PROV.wasDerivedFrom, plan_entity) in discussion_graph
    assert (mapped_entity, PROV.wasDerivedFrom, model_entity) in mapping_graph
    assert replay == completed
    assert accepted == [checked.checkpoints[0].result.reference]
    assert completed.checkpoints[-1].calls_used == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["source", "source_bytes", "recipe", "recipe_bytes"])
async def test_changed_mapping_inputs_cannot_reuse_prior_checked_acknowledgement(
    change,
):
    original = await mapping_preparation(mapping_recipe())
    saved = []
    accepted = []

    async def save(checkpoint):
        saved.append(checkpoint)

    async def accept(target, actor, operation):
        accepted.append(target.reference)
        return await accept_result(target, actor, operation)

    async with scripted_service([]) as service:
        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(run_bounded, accept=accept),
            save,
        )
        checked = await run(original, ports)
        assert checked.status == "paused" and checked.pending_step_id == "accept", [
            item.report for item in checked.checkpoints
        ]
        assert all(item.report.valid for item in checked.checkpoints)
        revised_source = tabular_source(
            value="Alicia" if change == "source_bytes" else "Alice",
            revision="corrected:2" if change == "source" else "import:1",
        )
        revised_recipe = (
            mapping_recipe(revision="2") if change == "recipe" else mapping_recipe()
        )
        if change == "recipe_bytes":
            revised_recipe = mapping_recipe(rationale="Reviewed person-name column")
        changed = await mapping_preparation(revised_recipe, revised_source)
        # Keep the run ID: rejection must come from changed frozen facts, not another run.
        changed = changed.model_copy(update={"run_id": original.run_id})
        with pytest.raises(IntegrityViolation) as rejected:
            await run(
                changed,
                ports,
                resume=checked.checkpoints,
                human_inputs={
                    "accept": HumanInput(
                        step_id="accept",
                        actor_id="owner",
                        reason="Old check",
                        payload={"operation_id": "stale-accept"},
                    )
                },
            )
        assert rejected.value.code == "integrity_violation"
        assert not accepted and saved == list(checked.checkpoints)
        rechecked = await run(changed, ports)
    assert rechecked.status == "paused" and rechecked.pending_step_id == "accept"
    assert rechecked.checkpoints[1].report.valid
    assert rechecked.checkpoints[0].input_sha256 != checked.checkpoints[0].input_sha256
