"""Bundled recipes end to end with a real KISSKI model; opt-in with --live-kisski.

These tests check that real model output passes through the one pipeline:
parsing, validation with correction rounds, pausing for review, human steps,
acceptance, recorded exchanges, per-call usage and provenance. They do not judge
domain quality; that stays with Johannes's manual test.

Real output varies. A run must either complete or end invalid with its issues,
exchange and usage recorded. An answer the checks still reject after its correction
rounds, a provider timeout or an outage is reported as xfail with the reason, so the
outcome stays visible without failing on model quality alone. Every run is saved
under --live-record-dir for scripts/compare_recorded_runs.py.
"""

import pytest
from rdflib.namespace import PROV, RDF

from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.pipeline.batch import BatchPorts, BatchService
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.runtime.software_revision import observed_software_revision
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import accept_result, prepared
from tests.support.live_kisski import LIVE_LIMITS, PROVIDER_LIMITS

pytestmark = pytest.mark.live

# Fictional regests in the style of the Repertorium Germanicum; not historical evidence.
REGESTS = {
    "regest-1": (
        "Petrus Lutke cler. Monast. dioc. de can. et preb. eccl. s. Martini "
        "Monast. vac. p.o. Johannis Smet 3. mai. 1452."
    ),
    "regest-2": (
        "Johannes de Bocholt presb. Traiect. dioc. de par. eccl. in Wesel "
        "Colon. dioc. vac. p. resign. Theoderici Kock 14. iun. 1453."
    ),
}
GUIDELINES = "resources/annotation/core-poc/guidelines.md"
LABELS = ("Person", "Pfründe", "Ehe", "Kirchliche Institution", "Ort")
CATEGORIES = ("Akteur", "Akteur-Rolle", "Familienstandszustand", "Institution")


def regest(identity):
    text = REGESTS[identity]
    document = document_reference(
        project_id="project",
        corpus_id="live-fixture",
        document_id=identity,
        revision="v1",
        text=text,
    )
    return SourceDocument(
        source_id=identity,
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document,
                segment_id="header",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )


def live_context(rootdir):
    return {
        "guidelines": GuidelinesContext(
            allowed_labels=LABELS,
            category_names=CATEGORIES,
            text=(rootdir / GUIDELINES).read_text(encoding="utf-8"),
        ),
        # The small test ontology cannot demand assertions about these regests.
        "policy": EvidenceRequirements(required_assertions=()),
    }


async def live_run(kisski, name, documents, rootdir):
    return await prepared(
        REGISTRY,
        name=name,
        documents=documents,
        extra_context=live_context(rootdir),
        selection=kisski.selection(),
        limits=LIVE_LIMITS,
        # Structured output needs low-variance sampling; KISSKI defaults differ per model.
        temperature=0.0,
    )


def human_steps(value):
    return {
        "review": HumanInput(
            step_id="review",
            actor_id="owner",
            reason="Live test: structural review only",
            payload={"decision": "accept"},
        ),
        "accept": HumanInput(
            step_id="accept",
            actor_id="owner",
            reason="Live test acceptance",
            payload={"operation_id": value.run_id + ":accept"},
        ),
    }


def assert_recorded(checkpoints):
    """Every model stage keeps its full exchange and per-call usage."""
    model_stages = [item for item in checkpoints if item.transcript]
    assert model_stages, "no model exchange was recorded"
    for item in model_stages:
        assert item.usage_by_call, f"{item.step_id} has no per-call usage"
        assert item.transcript[-1].role == "assistant"
    calls = checkpoints[-1].calls_used
    assert 1 <= calls <= LIVE_LIMITS.max_total_provider_calls


def assert_exact_annotations(checkpoint, document):
    draft = REGISTRY.codec(checkpoint.result.reference.kind).decode(checkpoint.result)
    entities = [
        *draft.header,
        *(entity for entry in draft.subentries for entity in entry),
    ]
    assert entities, "the model annotated nothing"
    for entity in entities:
        assert entity.type in LABELS
        assert entity.value in document.text


async def first_pass(kisski, value, name):
    """Run to the first pause; checkpoints are kept even if the provider stops."""
    saved = []

    async def save(checkpoint):
        saved.append(checkpoint)

    async with kisski.service() as service:
        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service, kisski.credentials()),
            StepServices(run_bounded, accept=accept_result),
            save,
            software=observed_software_revision(),
        )
        try:
            paused = await run(value, ports)
        except PROVIDER_LIMITS as error:
            kisski.record(name, value, tuple(saved))
            pytest.xfail(f"provider limit, not a pipeline failure: {error}")
    kisski.record(name, value, paused.checkpoints)
    return paused, ports


def rejection(paused):
    """A rejected model answer is a correct pipeline outcome; say which checks failed."""
    assert paused.status == "invalid"
    failed = paused.checkpoints[-1]
    assert not failed.report.valid and failed.report.issues
    assert all(item.report.valid for item in paused.checkpoints[:-1])
    assert_recorded(paused.checkpoints)
    codes = ", ".join(sorted({issue.code for issue in failed.report.issues}))
    return f"{failed.step_id}: model output rejected after corrections ({codes})"


async def run_to_completion(kisski, value, request, *, steps_before_review):
    paused, ports = await first_pass(kisski, value, f"{request.node.name}-paused")
    if paused.status == "invalid":
        pytest.xfail(rejection(paused))
    assert (paused.status, paused.pending_step_id) == ("paused", "review")
    assert len(paused.checkpoints) == steps_before_review
    assert_recorded(paused.checkpoints)
    result = await run(
        value, ports, resume=paused.checkpoints, human_inputs=human_steps(value)
    )
    kisski.record(request.node.name, value, result.checkpoints)
    assert result.status == "complete"
    # Resuming after review made no further model call.
    assert result.checkpoints[-1].calls_used == paused.checkpoints[-1].calls_used
    assert result.checkpoints[-1].result.reference.kind == "accepted"
    return paused, result


@pytest.mark.asyncio
async def test_annotation_recipe_with_a_real_model(kisski, request):
    document = regest("regest-1")
    value = await live_run(kisski, "annotation", (document,), request.config.rootpath)
    paused, _ = await run_to_completion(kisski, value, request, steps_before_review=1)
    assert_exact_annotations(paused.checkpoints[0], document)


@pytest.mark.asyncio
async def test_ner_opa_recipe_with_a_real_model(kisski, request):
    document = regest("regest-1")
    value = await live_run(kisski, "ner_opa", (document,), request.config.rootpath)
    paused, result = await run_to_completion(
        kisski, value, request, steps_before_review=3
    )
    assert_exact_annotations(paused.checkpoints[0], document)
    graph = build_provenance(
        value, result.checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    assert len(tuple(graph.subjects(RDF.type, PROV.Plan))) == 1
    assert len(tuple(graph.subjects(RDF.type, PROV.Activity))) >= 5


@pytest.mark.asyncio
async def test_annotation_batch_uses_the_same_recipe(kisski, request):
    documents = (regest("regest-1"), regest("regest-2"))
    template = await live_run(
        kisski, "annotation", documents[:1], request.config.rootpath
    )
    runs = []

    async def create(recipe, selected, automation):
        value = await live_run(kisski, "annotation", selected, request.config.rootpath)
        assert value.recipe == recipe
        return value

    async def execute(value):
        name = f"{request.node.name}-{value.documents[0].document.document_id}"
        paused, _ = await first_pass(kisski, value, name)
        runs.append((value, paused))
        return paused

    results = await BatchService(BatchPorts(create, execute)).start_batch(
        template.recipe, documents, AutomationPolicy()
    )
    assert len(results) == len(runs) == 2
    rejected = []
    for value, paused in runs:
        if paused.status == "invalid":
            rejected.append(rejection(paused))
            continue
        assert (paused.status, paused.pending_step_id) == ("paused", "review")
        assert_recorded(paused.checkpoints)
        source = next(
            item for item in documents if item.document == value.documents[0].document
        )
        assert_exact_annotations(paused.checkpoints[0], source)
    if rejected:
        pytest.xfail("; ".join(rejected))
