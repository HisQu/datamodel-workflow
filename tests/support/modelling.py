"""Synthetic modelling proposal and pinned closure fixtures shared across test modules."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from typing import Literal

import yaml
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter, ToolCall

from src.datamodel_workflow.corpus.config import CorpusSearchPolicy
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.datamodel_snapshots.models import SnapshotManifest, git_blob_sha
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.generation.prompts import (
    PromptSource, bundled_cq_prompt, bundled_modelling_prompt,
)
from src.datamodel_workflow.generation.modelling import (
    ModellingInput, PreparedModellingRun, prepare_modelling, run_modelling,
)
from src.datamodel_workflow.generation.modelling_output import ModellingOutput, encode_modelling_result
from src.datamodel_workflow.generation.search import SearchHit, SearchReceipt
from src.datamodel_workflow.generation.stages.modelling import SourceDocument
from src.datamodel_workflow.knowledge.config import KnowledgeConfig, ModuleOwnership
from src.datamodel_workflow.knowledge.loading import knowledge_from_frozen_inputs
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.text_references import document_reference, segment_reference
from src.datamodel_workflow.validation import (
    ContentInput,
    CompetencyQuestion,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    ValidationInput,
    ValidationPolicy,
)
from src.datamodel_workflow.validation.identity import digest
from src.datamodel_workflow.runtime.modelling import rebuild_modelling_tool_context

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


def cq_first_recipe() -> dict:
    """A typed CQ, plan and model recipe over the installed modelling prompt."""
    prompt = yaml.safe_load(bundled_modelling_prompt())
    prompt["schema_version"] = 2
    plan, model = prompt["stages"]
    model.pop("depends_on")
    model["inputs"] = {"plan": plan["id"]}
    model["messages"][-1]["template"] = model["messages"][-1]["template"].replace(
        "{stage.plan.output}", "{input.plan}",
    )
    cq = yaml.safe_load(bundled_cq_prompt())["stages"][0]
    plan["inputs"] = {"cqs": "questions"}
    plan["messages"][-1]["template"] += "\nPreserve these questions: {input.cqs}"
    prompt["stages"] = [cq, plan, model]
    return prompt


def cq_only_recipe() -> str:
    """Installed independent CQ prompt for shared worker/publication tests."""
    return bundled_cq_prompt()


def cq_response() -> str:
    return json.dumps({
        "questions": [{
            "id": "q1", "question": "Who petitioned?",
            "rationale": "The saved intent asks for petitioners.",
        }],
        "unresolved": ["The source does not establish the outcome."],
    })


def rdf_input(path: str, value: str) -> RdfInput:
    return RdfInput(path, value.encode(), utf8_sha256(value))


def source_document(identity: str, text: str) -> SourceDocument:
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


def modelling_base() -> ValidationInput:
    tbox = rdf_input("own.ttl", TBOX)
    imported = rdf_input("imported.ttl", IMPORTED_TBOX)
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
        "accepted-1", rdf_input("accepted.ttl", ACCEPTED_ABOX), "review:1",
        {"known": ExpectedAnswer("review:1", ask=True)},
    )
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(tbox, imported), abox=rdf_input("base-example.ttl", ABOX), cqs=(cq,),
        # Cross-platform behavioral fixtures should not assert pySHACL process speed.
        policy=ValidationPolicy(max_seconds=20),
        manifest_json=manifest.model_dump_json().encode(),
        accepted_examples=(fixture,),
    )


def modelling_inputs(**updates: object) -> ModellingInput:
    base = modelling_base()
    values: dict[str, object] = {
        "project_id": "rg", "branch": "proposal",
        "intent": "Model petitioners in both documents.",
        "sources": (source_document("s1", "Alice petitioned."),
                    source_document("s2", "Bob petitioned.")),
        "snapshot": DatamodelSnapshotRef(
            commit_sha="a" * 40, closure_sha256=base.closure_sha256,
        ),
        "selection": CompletionSelection(provider="test", model="test"),
        "configuration_sha256": "c" * 64, "base": base,
        "target_module_path": "own.ttl", "target_module_id": "own",
        "owned_namespaces": (EX,), "target_shapes_path": "own-shapes.ttl",
        "target_cqs_path": "own-cqs.json",
        "context_text": "Petition is a class in the pinned module.",
        "index_identity_sha256": "d" * 64,
        "feedback_limit": 0, "request_token_budget": 100_000,
    }
    values.update(updates)
    return ModellingInput.model_validate(values)


def search_prepared(
    *, model: bool = False, search_stage: Literal["plan", "model"] = "plan",
) -> PreparedModellingRun:
    """A CQ or composed model run with one installed scoped search tool."""
    release = release_inputs() if model else None
    base = release.base if release is not None else modelling_base()
    assert base.manifest_json is not None
    owner = ModuleOwnership(
        module_id="own", ontology_iri=EX + "ontology",
        repository="HisQu/test", path="own.ttl", owned_namespaces=(EX,),
    )
    knowledge_config = KnowledgeConfig(modules=(owner,))
    knowledge = knowledge_from_frozen_inputs(
        SnapshotManifest.model_validate_json(base.manifest_json),
        base.modules, knowledge_config, token_budget=100_000,
    )
    recipe = yaml.safe_load(bundled_modelling_prompt() if model else bundled_cq_prompt())
    if search_stage == "model" and not model:
        raise ValueError("model-stage search requires a composed model recipe")
    recipe["stages"][1 if search_stage == "model" else 0]["tools"] = ["corpus_search"]
    inputs = modelling_inputs(
        base=base, knowledge_config=knowledge_config,
        index_identity_sha256=knowledge.index.identity_sha256,
        context_text=knowledge.context.text,
        corpus_search_policy=CorpusSearchPolicy(),
        **({"shape_modules": release.shape_modules,
            "snapshot": release.snapshot} if release is not None else {}),
    )
    return prepare_modelling(
        inputs, prompt_yaml=yaml.safe_dump(recipe, sort_keys=False), source=SOURCE,
    )


async def search_output(
    *, model: bool = False, search_stage: Literal["plan", "model"] = "plan",
) -> tuple[PreparedModellingRun, ModellingOutput, SourceDocument]:
    """Execute a scripted search and retain its normal typed stage transcript."""
    prepared = search_prepared(model=model, search_stage=search_stage)
    discovered = source_document("discovered", "Alice appears in another petition.")
    policy = prepared.inputs.corpus_search_policy
    assert policy is not None

    async def search(query: str, limit: int) -> SearchReceipt:
        assert (query, limit) == ("Alice", policy.default_results)
        return SearchReceipt(
            project_id="rg", corpus_id="corpus", query=query,
            normalized_query=policy.normalized_query(query), limit=limit,
            visibility_version=3, candidate_count=1, candidate_cap=policy.candidate_cap,
            incomplete=False, hits=(SearchHit(source=discovered, score=1.25),),
        )

    cited_model = json.loads(model_response()) if model else None
    if cited_model is not None:
        cited_model["evidence"][0].update(
            source_id=discovered.source_id, segment_id="all",
            start=0, end=5, quote="Alice",
        )
    search_call = Message(role="assistant", tool_calls=(ToolCall(
        id="find", name="corpus_search", arguments={"query": "Alice"},
    ),))
    if model:
        messages = [Message(role="assistant", content=plan_response()),
                    Message(role="assistant", content=json.dumps(cited_model))]
        messages.insert(1 if search_stage == "model" else 0, search_call)
    else:
        messages = [search_call, Message(role="assistant", content=cq_response())]
    replies = [CompletionResponse(message=message) for message in messages]
    async with CompletionService(MockAdapter(replies)) as completion:
        result = await run_modelling(
            prepared, service=completion,
            tool_context=rebuild_modelling_tool_context(prepared),
            corpus_search=search,
        )
    assert result.status == "proposed"
    return prepared, encode_modelling_result(prepared, result), discovered


def release_inputs(*, linked: bool = False) -> ModellingInput:
    """Synthetic pinned shape/CQ closure shared by draft and release contract tests."""
    base = modelling_base()
    own_shape = f"@prefix own: <{EX}> . @prefix sh: <http://www.w3.org/ns/shacl#> . own:BaseShape a sh:NodeShape ; sh:targetClass own:Petition .".encode()
    import_shape = b"<https://external.test/Shape> a <http://www.w3.org/ns/shacl#NodeShape> ."
    shapes = (RdfInput("own-shapes.ttl", own_shape, digest(own_shape)),
              RdfInput("import-shapes.ttl", import_shape, digest(import_shape)))
    def catalogue(module: str) -> ContentInput:
        content = json.dumps({"schema_version": 1, "module_id": module,
                              "cqs": [asdict(cq) for cq in base.cqs
                                      if cq.module_id == module]}).encode()
        return ContentInput(f"{module}-cqs.json", content, digest(content))
    catalogues = {module: catalogue(module) for module in ("own", "imported")}
    source_by_path = {item.path: item for item in base.modules}
    source_by_path.update({item.path: item for item in shapes})
    source_by_path.update({item.path: item for item in catalogues.values()})
    def pin(path: str) -> dict[str, str]:
        item = source_by_path[path]
        return {"repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": path, "sha256": item.sha256,
                "blob_sha": git_blob_sha(item.content)}
    manifest_payload = {
        "root_module_ids": ["own", "imported"], "import_edges": [],
        "modules": [{"module_id": module, "ontology_iri": iri,
                     "declaration_present": True, "tbox": pin(tbox),
                     "artifacts": [{"role": "shapes", "source": pin(shape)},
                                   {"role": "cqs", "source": pin(cqs)}]}
                    for module, iri, tbox, shape, cqs in (
                        ("own", EX + "ontology", "own.ttl", "own-shapes.ttl", "own-cqs.json"),
                        ("imported", "https://external.test/ontology", "imported.ttl",
                         "import-shapes.ttl", "imported-cqs.json"))]}
    if linked:
        linked_url = "https://linked.test/ontology"
        linked_bytes = b"<https://linked.test/Term> a <http://www.w3.org/2002/07/owl#Class> .\n"
        manifest_payload.update({
            "schema_version": 2,
            "linked_data": {"policy": {}, "discovery_version": "test",
                            "canonicalizer": "test", "documents": [{
                                "requested_url": linked_url, "final_url": linked_url,
                                "media_type": "text/turtle", "rdf_format": "turtle",
                                "raw_sha256": digest(linked_bytes),
                                "canonical_sha256": digest(linked_bytes),
                                "ontology_iris": []}], "resolutions": []},
        })
        base = replace(base, modules=(*base.modules,
                                      RdfInput(linked_url, linked_bytes, digest(linked_bytes))))
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest_payload))
    base = replace(base, closure_sha256=manifest.closure_sha256,
                   manifest_json=manifest.model_dump_json().encode(),
                   shapes=shapes[0], cq_catalogues=catalogues)
    return modelling_inputs(base=base, shape_modules=shapes,
                           snapshot=DatamodelSnapshotRef(commit_sha="a" * 40,
                                                        closure_sha256=base.closure_sha256))


def plan_response() -> str:
    return json.dumps({
        "summary": "The documents name petitioners, but the model is a proposal.",
        "questions": [{
            "id": "q1", "question": "Who petitioned?",
            "rationale": "The intent asks for petitioners.",
        }],
    })


def model_response(**updates: object) -> str:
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


def artifact_response(kind: str) -> str:
    """Strict independent response drawn from the shared full candidate fixture."""
    model = json.loads(model_response())
    fields = {
        "tbox": ("summary", "tbox", "tbox_removals_nt"),
        "abox": ("summary", "abox", "evidence"),
        "shacl": ("summary", "shapes", "shape_removals_nt"),
        "model": ("summary", "queries"),
    }
    return json.dumps({key: model[key] for key in fields[kind] if key in model})


def artifact_recipe(kind: str) -> str:
    """One independent stage from the installed, server-owned artifact prompts."""
    recipe = {"schema_version": 2, "id": f"{kind}_only_test",
              "stages": [artifact_stage(kind)]}
    return yaml.safe_dump(recipe, sort_keys=False, allow_unicode=True)


def artifact_stage(kind: str) -> dict[str, object]:
    """Copy one bundled stage with its shared text resolved by the prompt owner."""
    from src.datamodel_workflow.generation.prompts import (
        bundled_artifact_stages_prompt, expanded_stage_messages, parse_prompt_set,
    )

    prompt = parse_prompt_set(bundled_artifact_stages_prompt())
    stage = next(item for item in prompt.stages if item.id == kind)
    return stage.model_copy(update={
        "messages": expanded_stage_messages(prompt, stage.id),
    }).model_dump(mode="json")


def verification_recipe() -> str:
    """Installed composed checker recipe with four paid proposal stages."""
    from src.datamodel_workflow.generation.prompts import bundled_modelling_prompt
    from src.datamodel_workflow.generation.starters import build_starters

    starter = next(item for item in build_starters(SOURCE, bundled_modelling_prompt())
                   if item.id == "rg_cq_shacl_verification_v1")
    return yaml.safe_dump(starter.prompt_set.model_dump(mode="json"), sort_keys=False,
                          allow_unicode=True)


def assessment_recipe() -> str:
    """Installed cited assessment recipe over the exact offline checker result."""
    from src.datamodel_workflow.generation.prompts import bundled_modelling_prompt
    from src.datamodel_workflow.generation.starters import build_starters

    starter = next(item for item in build_starters(SOURCE, bundled_modelling_prompt())
                   if item.id == "rg_cq_shacl_assessment_v1")
    return yaml.safe_dump(starter.prompt_set.model_dump(mode="json"), sort_keys=False,
                          allow_unicode=True)


def assessment_response(
    *, input_name: str = "artifact", pointer: str = "/summary",
    quote: str = "Add a petitioner relation", severity: str = "concern",
) -> str:
    return json.dumps({
        "summary": "The draft needs human review.",
        "findings": [{
            "severity": severity,
            "observation": "The proposal leaves a question for the historian.",
            "rationale": "The cited draft text requires interpretation.",
            "citations": [{"input": input_name, "pointer": pointer, "quote": quote}],
        }],
    })


def typed_modelling_recipe(*, terminal_plan: str = "replan") -> str:
    """Four-stage user recipe with explicit plan and prior-model bindings."""
    from src.datamodel_workflow.generation.prompts import bundled_modelling_prompt

    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["schema_version"] = 2
    first, model = recipe["stages"]
    first["inputs"] = {}
    model.pop("depends_on")
    model["id"] = "model_a"
    model["inputs"] = {"plan": "plan"}
    model["messages"][-1]["template"] = model["messages"][-1]["template"].replace(
        "{stage.plan.output}", "{input.plan}",
    )
    replan = json.loads(json.dumps(first))
    replan["id"] = "replan"
    replan["inputs"] = {"prior_model": "model_a"}
    replan["messages"][-1]["template"] += "\nPrevious model:\n{input.prior_model}\n"
    final = json.loads(json.dumps(model))
    final["id"] = "model_b"
    final["inputs"] = {"plan": terminal_plan, "prior_model": "model_a"}
    final["messages"][-1]["template"] += "\nPrevious model:\n{input.prior_model}\n"
    if terminal_plan == "plan":
        # Keep the later plan in the terminal's ancestry while the terminal
        # deliberately selects the first plan for its own question contract.
        intermediate = json.loads(json.dumps(final))
        intermediate["id"] = "model_from_replan"
        intermediate["inputs"] = {"plan": "replan", "prior_model": "model_a"}
        final["inputs"]["prior_model"] = intermediate["id"]
        recipe["stages"] = [first, model, replan, intermediate, final]
    else:
        recipe["stages"] = [first, model, replan, final]
    return yaml.safe_dump(recipe, sort_keys=False, allow_unicode=True)




def cq_question(identifier: str, text: str) -> dict[str, str]:
    """A complete researcher-authored question for decision and lineage tests."""
    return {"id": identifier, "question": text, "rationale": "Research reason", "scope": "document"}
