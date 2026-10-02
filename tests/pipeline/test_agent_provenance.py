"""Who acted is versioned by recorded values only; delegation is per activity."""

import json

import pytest
from gta.completion import CompletionResponse as GTAResponse
from gta.completion import CompletionService, Message as GTAMessage, MockAdapter
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.completion import (
    CallRecord,
    ClientFacts,
    CompletionRequest,
    Message,
    SamplingSettings,
)
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.pipeline.models import RecordedRun, SoftwareRevision
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.recording import verified_recorded_results
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime import software_revision
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.provider import GTAProvider, build_provider_execution
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import (
    accept_result,
    model_response,
    plan_response,
    prepared,
    scripted_service,
)

OA_ANNOTATION = URIRef("http://www.w3.org/ns/oa#Annotation")
SOFTWARE = SoftwareRevision(version="1.1.0", revision="a" * 40, modified=False)


async def completed_run(software=SOFTWARE):
    value = await prepared(REGISTRY)
    async with scripted_service(
        [
            'Header:\nEntities: [Person: "Alice"]\nSubentries:',
            plan_response(),
            model_response(),
        ]
    ) as service:

        async def save(checkpoint):
            return None

        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(run_bounded, accept=accept_result),
            save,
            software=software,
        )
        paused = await run(value, ports)
        human = {
            "review": HumanInput(
                step_id="review",
                actor_id="owner",
                reason="Checked",
                payload={"decision": "accept"},
            ),
            "accept": HumanInput(
                step_id="accept",
                actor_id="owner",
                reason="Accept",
                payload={"operation_id": value.run_id + ":accept"},
            ),
        }
        result = await run(value, ports, resume=paused.checkpoints, human_inputs=human)
    assert result.status == "complete"
    return value, result.checkpoints


def agents(graph):
    return {
        str(graph.value(agent, DCTERMS.identifier)): agent
        for agent in graph.subjects(RDF.type, PROV.SoftwareAgent)
    }


def with_calls(checkpoints, **changes):
    """The same history with changed recorded call facts on every model call."""
    return tuple(
        item.model_copy(
            update={
                "calls": tuple(
                    call.model_copy(
                        update=changes(call) if callable(changes) else changes
                    )
                    for call in item.calls
                )
            }
        )
        for item in checkpoints
    )


@pytest.mark.asyncio
async def test_checkpoints_record_each_call_and_the_dmw_revision():
    _, checkpoints = await completed_run()
    model_steps = [item for item in checkpoints if item.usage_by_call]
    assert [item.step_id for item in model_steps] == ["annotate", "plan", "turtle"]
    for item in checkpoints:
        assert item.software == SOFTWARE
        assert len(item.calls) == len(item.usage_by_call)
    call = model_steps[0].calls[0]
    assert (call.provider, call.requested_model) == ("test", "test")


@pytest.mark.asyncio
async def test_agents_are_labelled_by_version_and_reported_model():
    value, checkpoints = await completed_run()
    labels = set(agents(build_provenance(value, checkpoints, REGISTRY)))
    assert "DMW 1.1.0 (aaaaaaaaaaaa)" in labels
    assert any(
        label.startswith("test test, reported model unknown") for label in labels
    )
    reported = with_calls(checkpoints, provider_model="test-2026-10-01")
    labels = set(agents(build_provenance(value, reported, REGISTRY)))
    assert any(label.startswith("test test-2026-10-01 (") for label in labels)


@pytest.mark.asyncio
async def test_same_configuration_in_two_runs_gives_the_same_agents():
    first = await completed_run()
    second = await completed_run()
    assert first[0].run_id != second[0].run_id
    assert set(agents(build_provenance(*first, REGISTRY)).values()) == set(
        agents(build_provenance(*second, REGISTRY)).values()
    )


@pytest.mark.asyncio
async def test_a_reported_model_is_identity_but_the_client_environment_is_not():
    value, checkpoints = await completed_run()
    base = set(agents(build_provenance(value, checkpoints, REGISTRY)).values())
    client = ClientFacts(
        adapter_id="gta.Adapter", gta_version="0.5.0", sdk_version="2.0"
    )
    newer_client = with_calls(checkpoints, client=client)
    graph = build_provenance(value, newer_client, REGISTRY)
    assert set(agents(graph).values()) == base
    exchanges = [
        json.loads(str(value_))
        for exchange in graph.subjects(DCTERMS.type, Literal("model-exchange"))
        for value_ in graph.objects(exchange, PROV.value)
    ]
    assert all(item["call"]["client"]["gta_version"] == "0.5.0" for item in exchanges)
    other_model = with_calls(checkpoints, provider_model="another-model")
    assert set(agents(build_provenance(value, other_model, REGISTRY)).values()) != base
    newer_dmw = tuple(
        item.model_copy(
            update={"software": SOFTWARE.model_copy(update={"revision": "b" * 40})}
        )
        for item in checkpoints
    )
    assert set(agents(build_provenance(value, newer_dmw, REGISTRY)).values()) != base


@pytest.mark.asyncio
async def test_delegation_is_qualified_per_activity_and_never_global():
    value, checkpoints = await completed_run()
    graph = build_provenance(value, checkpoints, REGISTRY)
    assert not list(graph.triples((None, PROV.actedOnBehalfOf, None)))
    labels = agents(graph)
    dmw = labels["DMW 1.1.0 (aaaaaaaaaaaa)"]
    delegations = list(graph.objects(dmw, PROV.qualifiedDelegation))
    software_steps = [item for item in checkpoints if item.actor_mode == "software"]
    assert len(delegations) == len(software_steps)
    owner = next(graph.subjects(RDF.type, PROV.Person))
    for node in delegations:
        assert graph.value(node, PROV.agent) == owner
        action = graph.value(node, PROV.hadActivity)
        assert (action, PROV.wasAssociatedWith, dmw) in graph
    model = next(agent for label, agent in labels.items() if label.startswith("test "))
    for node in graph.objects(model, PROV.qualifiedDelegation):
        assert graph.value(node, PROV.agent) == dmw
    # Human steps are the person's own and delegate nothing.
    human = [item for item in checkpoints if item.actor_mode == "person"]
    assert human and owner not in set(graph.subjects(PROV.qualifiedDelegation, None))


@pytest.mark.asyncio
async def test_rebuilding_an_old_run_gives_the_identical_graph():
    value, checkpoints = await completed_run()
    first = set(build_provenance(value, checkpoints, REGISTRY))
    assert first == set(build_provenance(value, checkpoints, REGISTRY))


@pytest.mark.asyncio
async def test_unknown_values_stay_absent_and_old_records_still_build():
    value, checkpoints = await completed_run(software=None)
    graph = build_provenance(value, checkpoints, REGISTRY)
    assert "DMW unknown version (unknown revision)" in agents(graph)
    assert not any("None" in str(term) for triple in graph for term in triple)
    old = tuple(
        item.model_copy(update={"calls": (), "software": None}) for item in checkpoints
    )
    labels = agents(build_provenance(value, old, REGISTRY))
    assert any("reported model unknown" in label for label in labels)


@pytest.mark.asyncio
async def test_generation_settings_actually_sent_are_used_entities():
    value, checkpoints = await completed_run()
    sent = with_calls(
        checkpoints,
        sampling=SamplingSettings(temperature=0.0, top_p=0.9, source="request"),
    )
    graph = build_provenance(value, sent, REGISTRY)
    settings = list(graph.subjects(DCTERMS.type, Literal("generation-settings")))
    assert len(settings) == 1  # equal settings collapse into one entity
    recorded = json.loads(str(graph.value(settings[0], PROV.value)))
    assert recorded == {
        "max_output_tokens": value.limits.max_output_tokens,
        "source": "request",
        "temperature": 0.0,
        "top_p": 0.9,
    }
    assert len(set(graph.subjects(PROV.used, settings[0]))) == 3


@pytest.mark.asyncio
async def test_model_results_carry_assertion_level_provenance():
    value, checkpoints = await completed_run()
    graph = build_provenance(value, checkpoints, REGISTRY)
    annotations = list(graph.subjects(RDF.type, OA_ANNOTATION))
    assert annotations, "each evidenced assertion gets a source annotation"


@pytest.mark.asyncio
async def test_a_call_record_count_that_differs_from_usage_is_rejected():
    value, checkpoints = await completed_run()
    broken = tuple(
        item.model_copy(update={"calls": item.calls * 2}) if item.calls else item
        for item in checkpoints
    )
    with pytest.raises(IntegrityViolation):
        verified_recorded_results(
            RecordedRun(prepared=value, checkpoints=broken), REGISTRY
        )


@pytest.mark.asyncio
async def test_reported_provider_facts_reach_the_call_record():
    reply = GTAResponse(
        message=GTAMessage(role="assistant", content="ok"),
        provider_model="gemma-4-31b-it-0925",
        request_id="req-1",
        runtime_facts={"adapter_id": "gta.Adapter", "gta_version": "0.4.0a1"},
        sampling={"temperature": 1.0, "top_p": 0.95, "source": "model_default"},
    )
    provider = GTAProvider(CompletionService(MockAdapter([reply])))
    request = CompletionRequest(
        provider="openai",
        model="gemma-4-31b-it",
        messages=(Message(role="user", content="hi"),),
        connection_mode="mock",
    )
    response = await provider.complete(request)
    call = CallRecord.observed(request, response)
    assert call.provider_model == "gemma-4-31b-it-0925"
    assert call.client.gta_version == "0.4.0a1"
    assert (call.sampling.temperature, call.sampling.source) == (1.0, "model_default")


def test_software_revision_prefers_a_valid_deployment_value(monkeypatch):
    software_revision.observed_software_revision.cache_clear()
    monkeypatch.setenv("DMW_REVISION", "C" * 40)
    try:
        observed = software_revision.observed_software_revision()
        assert observed.revision == "c" * 40
        software_revision.observed_software_revision.cache_clear()
        monkeypatch.setenv("DMW_REVISION", "not-a-commit")
        assert software_revision.observed_software_revision().revision != "not-a-commit"
    finally:
        software_revision.observed_software_revision.cache_clear()


@pytest.mark.asyncio
async def test_review_and_accept_record_the_status_they_set():
    value, checkpoints = await completed_run()
    graph = build_provenance(value, checkpoints, REGISTRY)
    statuses = list(graph.subjects(DCTERMS.type, Literal("assertion-status")))
    assert len(statuses) == 2  # the review decision and the acceptance
    model = next(item for item in checkpoints if item.step_id == "turtle")
    for node in statuses:
        recorded = json.loads(str(graph.value(node, PROV.value)))
        assert recorded["status"] == "accepted"
    targets = {
        json.loads(str(graph.value(node, PROV.value)))["target_sha256"]
        for node in statuses
    }
    assert model.result.reference.sha256 in targets


@pytest.mark.asyncio
async def test_assertion_selectors_include_frozen_materials():
    value, checkpoints = await completed_run()
    # The evidence source is a frozen material, rather than a run document.
    steps = tuple(
        step.model_copy(
            update={
                "context": {
                    **step.context,
                    "sources": {
                        **step.context["sources"],
                        "documents": [],
                        "materials": [
                            source.model_dump(mode="json") for source in value.documents
                        ],
                    },
                }
            }
        )
        if "sources" in step.context
        else step
        for step in value.steps
    )
    value = value.model_copy(update={"documents": (), "steps": steps})
    graph = build_provenance(value, checkpoints, REGISTRY)
    assert list(graph.subjects(RDF.type, OA_ANNOTATION))
    assert not list(graph.subjects(DCTERMS.type, Literal("unverified-source-evidence")))


@pytest.mark.asyncio
async def test_review_of_bound_alias_links_exact_original_reference():
    value, checkpoints = await completed_run()
    model = next(item.result for item in checkpoints if item.step_id == "turtle")
    reused = model.model_copy(
        update={
            "reference": model.reference.model_copy(
                update={"producer_id": "original-model"}
            )
        }
    )
    review = next(item for item in checkpoints if item.step_id == "review")
    codec = REGISTRY.codec("decision")
    decision = codec.decode(review.result).model_copy(
        update={"target": reused.reference}
    )
    review = review.model_copy(
        update={"result": codec.encode("review", decision, review.report)}
    )
    value = value.model_copy(update={"bound_inputs": {"reused_alias": reused}})
    graph = build_provenance(
        value,
        tuple(review if item.step_id == "review" else item for item in checkpoints),
        REGISTRY,
    )
    target = next(
        node
        for node in graph.subjects(DCTERMS.description, None)
        if json.loads(str(graph.value(node, DCTERMS.description))).get("producer_id")
        == "original-model"
    )
    statuses = list(graph.subjects(DCTERMS.type, Literal("assertion-status")))
    assert any((status, PROV.wasDerivedFrom, target) in graph for status in statuses)


@pytest.mark.asyncio
async def test_provenance_strips_opaque_state_from_all_message_homes():
    from datamodel_workflow.core.completion import SessionState

    value, checkpoints = await completed_run()
    state = SessionState(
        version=1,
        provider="test",
        model="test",
        connection_mode="mock",
        data={"private_cursor": "SECRET_REPLAY_STATE"},
    )
    checkpoint = checkpoints[0]
    transcript = tuple(
        message.model_copy(update={"provider_state": state})
        if message.role == "assistant"
        else message
        for message in checkpoint.transcript
    )
    turns = tuple(
        turn.model_copy(
            update={
                "assistant_message": turn.assistant_message.model_copy(
                    update={"provider_state": state}
                )
                if turn.assistant_message
                else None,
            }
        )
        for turn in checkpoint.turns
    )
    checkpoints = (
        checkpoint.model_copy(update={"transcript": transcript, "turns": turns}),
        *checkpoints[1:],
    )
    graph = build_provenance(value, checkpoints, REGISTRY)
    assert "SECRET_REPLAY_STATE" not in graph.serialize(format="nt")
    assert "SECRET_REPLAY_STATE" in checkpoints[0].model_dump_json()


@pytest.mark.asyncio
async def test_assertion_selectors_include_recorded_search_sources():
    from datamodel_workflow.corpus.config import CorpusSearchPolicy
    from datamodel_workflow.core.completion import ToolCall
    from datamodel_workflow.generation.search import SearchHit, SearchReceipt
    from tests.pipeline.fixtures import source_document

    value, checkpoints = await completed_run()
    extra = source_document("extra").model_copy(update={"source_id": "extra"})
    policy = CorpusSearchPolicy()
    receipt = SearchReceipt(
        project_id="project",
        corpus_id="corpus",
        query="Alice",
        normalized_query="Alice",
        limit=policy.default_results,
        visibility_version=1,
        candidate_count=1,
        candidate_cap=policy.candidate_cap,
        incomplete=False,
        hits=(SearchHit(source=extra, score=1),),
    )
    transcript = (
        Message(
            role="assistant",
            tool_calls=(
                ToolCall(
                    id="search", name="corpus_search", arguments={"query": "Alice"}
                ),
            ),
        ),
        Message(role="tool", tool_call_id="search", content=receipt.model_dump_json()),
    )
    first = value.steps[0]
    first = first.model_copy(
        update={
            "tools": ("corpus_search",),
            "context": {
                **first.context,
                "ontology": {
                    **first.context["ontology"],
                    "corpus_search_policy": policy.model_dump(mode="json"),
                },
            },
        }
    )
    value = value.model_copy(update={"steps": (first, *value.steps[1:])})
    changed = []
    for checkpoint in checkpoints:
        if checkpoint.ordinal == 0:
            checkpoint = checkpoint.model_copy(update={"transcript": transcript})
        if checkpoint.result and checkpoint.result.reference.kind == "model":
            codec = REGISTRY.codec("model")
            model = codec.decode(checkpoint.result)
            model = model.model_copy(
                update={
                    "evidence": tuple(
                        claim.model_copy(update={"source_id": "extra"})
                        for claim in model.evidence
                    )
                }
            )
            checkpoint = checkpoint.model_copy(
                update={
                    "result": codec.encode(checkpoint.step_id, model, checkpoint.report)
                }
            )
        changed.append(checkpoint)
    graph = build_provenance(value, tuple(changed), REGISTRY)
    assert list(graph.subjects(RDF.type, OA_ANNOTATION))
    assert not list(graph.subjects(DCTERMS.type, Literal("unverified-source-evidence")))
