"""Mode A proposal flow through the shared executor and WP10 checker, without providers."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter, RetryPolicy, Usage
from gta.completion.errors import RateLimitedError
from rdflib import Graph, URIRef

from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.datamodel_snapshots.models import SnapshotManifest
from src.datamodel_workflow.generation.context import CompletionSelection, PromptSource, SourceSection
from src.datamodel_workflow.generation.examples import Example
from src.datamodel_workflow.generation.modelling import (
    AnnotationSourceInput, ModellingInput, PriorModellingProposal,
    prepare_modelling, run_modelling,
)
from src.datamodel_workflow.generation.modelling_output import encode_modelling_result
from src.datamodel_workflow.generation.prompts import bundled_annotation_prompt, bundled_modelling_prompt
from src.datamodel_workflow.generation.stages.modelling import PlanProposal, SourceDocument
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.text_references import document_reference, segment_reference
from src.datamodel_workflow.validation import (
    CompetencyQuestion, ExpectedAnswer, RdfInput, RegressionFixture,
    ValidationInput, ValidationPolicy,
)

EX = "https://example.org/own#"
TBOX = f"""@prefix own: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
own:Petition a owl:Class .
"""
IMPORTED_TBOX = """@prefix ext: <https://external.test/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ext:Person a owl:Class .
"""
ABOX = f"""@prefix own: <{EX}> . own:p1 a own:Petition ."""
ACCEPTED_ABOX = f"""@prefix own: <{EX}> .
own:p1 a own:Petition ; own:petitioner own:alice .
"""
SOURCE = PromptSource(
    repository="HisQu/test", commit_sha="a" * 40,
    path="prompts/default/rg_modelling_v1.yaml", scope="default",
)


def _rdf(path: str, value: str) -> RdfInput:
    return RdfInput(path, value.encode(), utf8_sha256(value))


def _source(identity: str, text: str) -> SourceDocument:
    document = document_reference(
        project_id="rg", corpus_id="corpus", document_id=identity,
        revision="v1", text=text,
    )
    return SourceDocument(
        source_id=identity, document=document, text=text,
        segments=(segment_reference(
            document=document, segment_id="all", text=text, start=0, end=len(text),
        ),),
    )


def _base() -> ValidationInput:
    tbox = _rdf("own.ttl", TBOX)
    imported = _rdf("imported.ttl", IMPORTED_TBOX)
    manifest = SnapshotManifest.model_validate_json(json.dumps({
        "root_module_ids": ["own", "imported"], "import_edges": [],
        "modules": [{
            "module_id": "own", "ontology_iri": EX + "ontology",
            "declaration_present": True,
            "tbox": {
                "repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": tbox.path, "sha256": tbox.sha256, "blob_sha": "b" * 40,
            },
            "artifacts": [],
        }, {
            "module_id": "imported", "ontology_iri": "https://external.test/ontology",
            "declaration_present": True,
            "tbox": {
                "repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": imported.path, "sha256": imported.sha256, "blob_sha": "b" * 40,
            },
            "artifacts": [],
        }],
    }))
    cq = CompetencyQuestion(
        cq_id="known", question="Does a petition exist?", origin="human",
        revision="review:1", module_id="own", scope="document",
        query=f"ASK {{ ?s a <{EX}Petition> }}",
        expected=ExpectedAnswer("review:1", ask=True),
        reviewed_revision="review:1", source_commit_sha="a" * 40,
    )
    fixture = RegressionFixture(
        "accepted-1", _rdf("accepted.ttl", ACCEPTED_ABOX), "review:1",
        {"known": ExpectedAnswer("review:1", ask=True)},
    )
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(tbox, imported), abox=_rdf("base-example.ttl", ABOX), cqs=(cq,),
        policy=ValidationPolicy(), manifest_json=manifest.model_dump_json().encode(),
        accepted_examples=(fixture,),
    )


def _inputs(**updates: object) -> ModellingInput:
    base = _base()
    values: dict[str, object] = dict(
        project_id="rg", branch="proposal", intent="Model petitioners in both documents.",
        sources=(_source("s1", "Alice petitioned."), _source("s2", "Bob petitioned.")),
        snapshot=DatamodelSnapshotRef(
            commit_sha="a" * 40, closure_sha256=base.closure_sha256,
        ),
        selection=CompletionSelection(provider="test", model="test"),
        configuration_sha256="c" * 64, base=base,
        target_module_path="own.ttl", target_module_id="own",
        owned_namespaces=(EX,), target_shapes_path="own-shapes.ttl",
        context_text="Petition is a class in the pinned module.",
        index_identity_sha256="d" * 64,
        feedback_limit=0, request_token_budget=100_000,
    )
    values.update(updates)
    return ModellingInput.model_validate(values)


def _plan() -> str:
    return json.dumps({
        "summary": "The documents name petitioners, but the model is a proposal.",
        "questions": [{
            "id": "q1", "question": "Who petitioned?",
            "rationale": "The intent asks for petitioners.",
        }],
    })


def _model(**updates: object) -> str:
    value: dict[str, object] = {
        "summary": "Add a petitioner relation; source evidence identifies Alice.",
        "tbox": (
            f"@prefix own: <{EX}> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "own:Petition a owl:Class . own:petitioner a owl:ObjectProperty .\n"
        ),
        "abox": (
            f"@prefix own: <{EX}> .\n"
            "own:p1 a own:Petition ; own:petitioner own:alice .\n"
        ),
        "shapes": (
            f"@prefix own: <{EX}> .\n"
            "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
            "own:PetitionShape a sh:NodeShape ; sh:targetClass own:Petition ; "
            "sh:property [ sh:path own:petitioner ; sh:minCount 1 ] .\n"
        ),
        "queries": [{
            "question_id": "q1", "query": f"ASK {{ ?p <{EX}petitioner> ?who }}",
        }],
        "evidence": [{
            "subject_iri": EX + "p1", "predicate_iri": EX + "petitioner",
            "object": {"kind": "uri", "value": EX + "alice"},
            "source_id": "s1", "segment_id": "all", "start": 0, "end": 5,
            "quote": "Alice", "basis": "explicit",
        }],
    }
    value.update(updates)
    return json.dumps(value)


def _response(value: str) -> CompletionResponse:
    return CompletionResponse(
        message=Message(role="assistant", content=value),
        usage=Usage(input_tokens=100, output_tokens=100),
    )


def test_preparation_rejects_unpinned_module_or_shape_inputs() -> None:
    with pytest.raises(ValueError, match="module ID/path differs"):
        _inputs(target_module_id="imported")
    with pytest.raises(ValueError, match="every pinned shape artifact"):
        _inputs(shape_modules=(_rdf("forged-shapes.ttl", ""),))
    with pytest.raises(ValueError, match="must not replace an ontology"):
        _inputs(target_shapes_path="imported.ttl")


def test_accepted_examples_are_exact_frozen_prepared_inputs() -> None:
    source = _source("s1", "Alice petitioned.")
    example = Example(
        document=source.document, source_text=source.text,
        accepted_output={"entities": ["Alice"]},
        snapshot_sha256=_base().closure_sha256, score=0.7,
    )
    prepared = prepare_modelling(
        _inputs(examples=(example,), example_selection_reason="accepted_similarity"),
        prompt_yaml=bundled_modelling_prompt(), source=SOURCE,
    )
    restored = type(prepared).model_validate_json(prepared.model_dump_json())
    assert restored.inputs.examples == (example,)
    with pytest.raises(ValueError, match="outside prepared project or snapshot"):
        _inputs(examples=(replace(example, snapshot_sha256="0" * 64),))


@pytest.mark.asyncio
async def test_two_sources_plan_and_candidate_use_shared_checker_without_promotion() -> None:
    adapter = MockAdapter([_response(_plan()), _response(_model())])
    result = await run_modelling(
        prepare_modelling(_inputs(), prompt_yaml=bundled_modelling_prompt(), source=SOURCE),
        service=CompletionService(adapter),
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle"]
    assert all(stage.report.valid for stage in result.stages)
    assert len(adapter.requests) == 2
    assert any("Alice petitioned." in (message.content or "") and
               "Bob petitioned." in (message.content or "")
               for message in adapter.requests[0].messages)
    second = adapter.requests[1].messages
    assert all(_plan() not in (message.content or "") for message in adapter.requests[0].messages)
    assert any("Who petitioned?" in (message.content or "") for message in second)
    assert not any(message.role == "assistant" for message in second)
    checked = result.stages[-1].candidate
    assert checked is not None and checked.contracts is not None
    assert checked.contracts.regressions[0].cqs[0].comparison.status == "passed"
    assert checked.contracts.cqs[0].comparison.status == "passed"
    assert checked.contracts.cqs[1].comparison.status == "skipped"
    assert checked.contracts.cqs[1].cq_id.startswith("proposal:")
    assert checked.artifacts is not None and checked.artifacts.modules[0].sha256 != _base().modules[0].sha256
    assert checked.artifacts.modules[1].content == _base().modules[1].content
    candidate_tbox = Graph().parse(
        data=checked.artifacts.modules[0].content,
        format=checked.artifacts.modules[0].format,
    )
    assert (URIRef(EX + "petitioner"), None, None) in candidate_tbox
    assert checked.evidence_coverage_assessed is False
    assert any("coverage is unassessed" in warning for warning in checked.warnings)
    assert any("unreviewed proposals" in warning for warning in checked.warnings)


@pytest.mark.asyncio
async def test_invalid_plan_stops_before_model_stage_and_keeps_feedback() -> None:
    adapter = MockAdapter([_response("This is not a JSON plan.")])
    result = await run_modelling(
        prepare_modelling(_inputs(), prompt_yaml=bundled_modelling_prompt(), source=SOURCE),
        service=CompletionService(adapter),
    )
    assert result.status == "needs_review"
    assert len(adapter.requests) == len(result.stages) == 1
    assert result.stages[0].stage_id == "plan"
    assert result.stages[0].proposal is None
    assert result.stages[0].turns[0].raw_response == "This is not a JSON plan."
    assert {issue.code for issue in result.stages[0].report.issues} == {"invalid_json"}


@pytest.mark.asyncio
async def test_plain_intent_needs_no_preexisting_cq_catalogue() -> None:
    base = replace(_base(), cqs=(), accepted_examples=())
    adapter = MockAdapter([_response(_plan()), _response(_model())])
    result = await run_modelling(
        prepare_modelling(_inputs(base=base), prompt_yaml=bundled_modelling_prompt(), source=SOURCE),
        service=CompletionService(adapter),
    )
    assert result.status == "proposed"
    checked = result.stages[-1].candidate
    assert checked is not None and checked.contracts is not None
    assert len(checked.contracts.cqs) == 1
    assert checked.contracts.cqs[0].comparison.status == "skipped"


@pytest.mark.asyncio
async def test_imported_edit_stays_reviewable_and_prepared_mutation_is_rejected() -> None:
    changed = json.loads(_model())
    changed["tbox"] += (
        "<https://external.test/Person> "
        "<http://www.w3.org/2000/01/rdf-schema#label> 'changed' .\n"
    )
    adapter = MockAdapter([_response(_plan()), _response(json.dumps(changed))])
    prepared = prepare_modelling(
        _inputs(), prompt_yaml=bundled_modelling_prompt(), source=SOURCE,
    )
    result = await run_modelling(prepared, service=CompletionService(adapter))
    assert result.status == "needs_review"
    assert "invalid_owned_patch" in {issue.code for issue in result.stages[-1].report.issues}
    assert result.stages[-1].candidate is not None
    assert result.stages[-1].candidate.artifacts is None
    with pytest.raises(ValueError, match="prepared modelling inputs changed"):
        await run_modelling(
            prepared.model_copy(update={"prompt_yaml": prepared.prompt_yaml + "\n# modified"}),
            service=CompletionService(MockAdapter([])),
        )


@pytest.mark.asyncio
async def test_configured_refine_stage_receives_plan_and_previous_model() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    previous = prompt["stages"][1]
    refine = dict(previous)
    refine["id"] = "refine"
    refine["depends_on"] = ["plan", "turtle"]
    refine["messages"] = [dict(message) for message in previous["messages"]]
    refine["messages"][-1]["template"] += "\nPrevious candidate:\n{stage.turtle.output}\n"
    prompt["stages"].append(refine)
    adapter = MockAdapter([_response(_plan()), _response(_model()), _response(_model())])
    result = await run_modelling(
        prepare_modelling(_inputs(), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE),
        service=CompletionService(adapter),
    )
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle", "refine"]
    assert len(adapter.requests) == 3
    assert any("Previous candidate:" in (message.content or "") for message in adapter.requests[2].messages)
    assert not any(message.role == "assistant" for message in adapter.requests[2].messages)


@pytest.mark.asyncio
async def test_annotate_two_exact_sources_before_plan_and_model() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    annotate = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    prompt["stages"].insert(0, annotate)
    prompt["stages"][1]["depends_on"] = ["annotate"]
    prompt["stages"][1]["messages"][-1]["template"] += (
        "\nSource annotations:\n{stage.annotate.output}\n"
    )
    sections = tuple(AnnotationSourceInput(
        source_id=source.source_id,
        header=SourceSection(text=source.text, start=0, end=len(source.text)),
        allowed_labels=("Person",),
    ) for source in _inputs().sources)
    annotation = 'Header:\nEntities: [Person: "Alice"]\nSubentries:\n'
    annotation_two = 'Header:\nEntities: [Person: "Bob"]\nSubentries:\n'
    adapter = MockAdapter([
        _response(annotation), _response(annotation_two),
        _response(_plan()), _response(_model()),
    ])
    prepared = prepare_modelling(
        _inputs(annotation_sources=sections), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE,
    )
    result = await run_modelling(prepared, service=CompletionService(adapter))
    assert result.status == "proposed", result.stages
    assert [stage.stage_id for stage in result.stages] == [
        "annotate", "annotate", "plan", "turtle",
    ]
    assert [stage.source_id for stage in result.stages[:2]] == ["s1", "s2"]
    assert "Alice" in (adapter.requests[2].messages[-1].content or "")
    assert "Bob" in (adapter.requests[2].messages[-1].content or "")
    assert not any(message.role == "assistant" for message in adapter.requests[2].messages)


def test_annotation_configuration_requires_exact_server_sections_and_plan_dependency() -> None:
    import yaml

    prompt = yaml.safe_load(bundled_modelling_prompt())
    prompt["stages"].insert(0, yaml.safe_load(bundled_annotation_prompt())["stages"][0])
    prompt["stages"][1]["depends_on"] = ["annotate"]
    prompt["stages"][1]["messages"][-1]["template"] += "\n{stage.annotate.output}"
    with pytest.raises(ValueError, match="exact per-source sections"):
        prepare_modelling(_inputs(), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE)
    sections = (AnnotationSourceInput(
        source_id="s1", header=SourceSection(text="Alice petitioned.", start=0, end=17),
        allowed_labels=("Person",),
    ),)
    with pytest.raises(ValueError, match="every selected source"):
        _inputs(annotation_sources=sections)
    prompt["stages"][1]["messages"][-1]["template"] = prompt["stages"][1]["messages"][-1]["template"].replace(
        "\n{stage.annotate.output}", "",
    )
    with pytest.raises(ValueError, match="must consume configured source annotations"):
        prepare_modelling(_inputs(), prompt_yaml=yaml.safe_dump(prompt), source=SOURCE)


@pytest.mark.asyncio
async def test_rate_limit_after_plan_keeps_replayable_partial_draft() -> None:
    adapter = MockAdapter([_response(_plan()), RateLimitedError(retry_after=60.0)])
    prepared = prepare_modelling(
        _inputs(), prompt_yaml=bundled_modelling_prompt(), source=SOURCE,
    )
    result = await run_modelling(
        prepared, service=CompletionService(adapter, policy=RetryPolicy(max_attempts=1)),
    )
    assert result.status == "needs_review"
    assert [stage.stage_id for stage in result.stages] == ["plan", "turtle"]
    assert isinstance(result.stages[0].proposal, PlanProposal)
    assert result.stages[1].proposal is None
    assert result.stages[1].report.issues[0].code == "rate_limited"
    durable = encode_modelling_result(prepared, result).model_dump(mode="json")
    assert durable["stages"][0]["proposal"]["questions"][0]["id"] == "q1"
    assert durable["report"]["valid"] is False


@pytest.mark.asyncio
async def test_durable_output_carries_actual_summaries_patches_and_cq_delta() -> None:
    previous_value = json.loads(_plan())
    previous_value["questions"].append({
        "id": "q3", "question": "What was the petition outcome?",
        "rationale": "The earlier intent asked for outcomes.",
    })
    previous = PlanProposal.model_validate_json(json.dumps(previous_value))
    prior = PriorModellingProposal(artifact_ref="draft:1", plan=previous)
    changed = json.loads(_plan())
    changed["questions"][0]["question"] = "Which people petitioned?"
    changed["questions"][0]["rationale"] = "The correction asks for people."
    changed["questions"].append({
        "id": "q2", "question": "When did they petition?",
        "rationale": "The correction asks for dates.",
    })
    model = json.loads(_model())
    model["queries"].append({
        "question_id": "q2", "query": f"ASK {{ ?p a <{EX}Petition> }}",
    })
    adapter = MockAdapter([_response(json.dumps(changed)), _response(json.dumps(model))])
    prepared = prepare_modelling(
        _inputs(correction="Include dates and identify the people.", prior_proposal=prior),
        prompt_yaml=bundled_modelling_prompt(), source=SOURCE,
    )
    result = await run_modelling(prepared, service=CompletionService(adapter))
    assert result.status == "proposed"
    output = encode_modelling_result(prepared, result)
    durable = output.model_dump(mode="json")
    assert durable["kind"] == "datamodel"
    assert durable["assistant_messages"][0]["text"] == changed["summary"]
    assert durable["assistant_messages"][0]["text_origin"] == "proposal_summary"
    assert {change["kind"] for change in durable["cq_changes"]} == {
        "added", "revised", "dropped",
    }
    assert next(change for change in durable["cq_changes"]
                if change["kind"] == "dropped")["rationale"] is None
    candidate = durable["stages"][-1]["candidate"]
    assert candidate["tbox_patch"]["additions_nt"]
    assert candidate["modules"][0]["content"]
    assert candidate["contract_report"]["report_sha256"]
    assert durable["stages"][-1]["proposal"]["evidence"][0]["source_id"] == "s1"
    assert durable["stages"][0]["rounds"][0]["response_index"] >= 0
    json.dumps(durable)
