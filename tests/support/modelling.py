"""Synthetic modelling proposal and pinned closure fixtures shared across test modules."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json
from dataclasses import asdict, replace
from typing import Literal

import yaml
from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    ToolCall,
)

from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.checking import DraftEditScope, EvidenceRequirements
from datamodel_workflow.generation.limits import RunLimits
from datamodel_workflow.generation.examples import AcceptedExampleGroup
from datamodel_workflow.generation.saved_artifacts import SelectedSavedArtifact
from datamodel_workflow.generation.modelling_inputs import (
    AnnotationSourceInput,
    PriorModellingProposal,
    SelectedCQs,
    SelectedSourceAnnotation,
    ModellingScope,
    ModellingEvidence,
    ModellingReuse,
    ModellingContext,
    ModellingInstruction,
    ModellingTarget,
    ModellingExecution,
)
from datamodel_workflow.generation.prompts import (
    PromptSource,
    bundled_cq_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.generation.modelling import (
    ModellingInput,
    PreparedModellingRun,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
)
from datamodel_workflow.generation.search import SearchHit, SearchReceipt
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.knowledge.config import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.knowledge.loading import knowledge_from_frozen_inputs
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.validation.models import (
    ContentInput,
    CompetencyQuestion,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.validation.identity import digest
from datamodel_workflow.runtime.modelling import rebuild_modelling_tool_context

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
    repository="HisQu/test",
    commit_sha="a" * 40,
    path="prompts/default/rg_modelling_v1.yaml",
    scope="default",
)


def cq_first_recipe() -> dict:
    """A typed CQ, plan and model recipe over the installed modelling prompt."""
    prompt = yaml.safe_load(bundled_modelling_prompt())
    plan, model = prompt["stages"]
    cq = yaml.safe_load(bundled_cq_prompt())["stages"][0]
    plan["inputs"] = {"cqs": "questions"}
    plan["messages"][-1]["template"] += "\nPreserve these questions: {input.cqs}"
    prompt["stages"] = [cq, plan, model]
    return prompt


def cq_only_recipe() -> str:
    """Installed independent CQ prompt for shared worker/publication tests."""
    return bundled_cq_prompt()


def cq_response() -> str:
    return json.dumps(
        {
            "questions": [
                {
                    "id": "q1",
                    "question": "Who petitioned?",
                    "rationale": "The saved intent asks for petitioners.",
                }
            ],
            "unresolved": ["The source does not establish the outcome."],
        }
    )


def rdf_input(path: str, value: str) -> RdfInput:
    return RdfInput(path, value.encode(), utf8_sha256(value))


def source_document(identity: str, text: str) -> SourceDocument:
    document = document_reference(
        project_id="rg",
        corpus_id="corpus",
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
                segment_id="all",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )


def modelling_base() -> ValidationInput:
    tbox = rdf_input("own.ttl", TBOX)
    imported = rdf_input("imported.ttl", IMPORTED_TBOX)
    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["own", "imported"],
                "import_edges": [],
                "modules": [
                    {
                        "module_id": "own",
                        "ontology_iri": EX + "ontology",
                        "declaration_present": True,
                        "tbox": {
                            "repository": "HisQu/test",
                            "commit_sha": "a" * 40,
                            "path": tbox.path,
                            "sha256": tbox.sha256,
                            "blob_sha": "b" * 40,
                        },
                        "artifacts": [],
                    },
                    {
                        "module_id": "imported",
                        "ontology_iri": "https://external.test/ontology",
                        "declaration_present": True,
                        "tbox": {
                            "repository": "HisQu/test",
                            "commit_sha": "a" * 40,
                            "path": imported.path,
                            "sha256": imported.sha256,
                            "blob_sha": "b" * 40,
                        },
                        "artifacts": [],
                    },
                ],
            }
        )
    )
    cq = CompetencyQuestion(
        cq_id="known",
        question="Does a petition exist?",
        origin="human",
        revision="review:1",
        module_id="own",
        scope="document",
        query=f"ASK {{ ?s a <{EX}Petition> }}",
        expected=ExpectedAnswer("review:1", ask=True),
        reviewed_revision="review:1",
        source_commit_sha="a" * 40,
    )
    fixture = RegressionFixture(
        "accepted-1",
        rdf_input("accepted.ttl", ACCEPTED_ABOX),
        "review:1",
        {"known": ExpectedAnswer("review:1", ask=True)},
    )
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(tbox, imported),
        abox=rdf_input("base-example.ttl", ABOX),
        cqs=(cq,),
        # Cross-platform behavioral fixtures should not assert pySHACL process speed.
        policy=ValidationPolicy(max_seconds=20),
        manifest_json=manifest.model_dump_json().encode(),
        accepted_examples=(fixture,),
    )


def modelling_scope(
    *,
    project_id: str = "rg",
    branch: str = "proposal",
    snapshot: DatamodelSnapshotRef | None = None,
    configuration_sha256: str = "c" * 64,
) -> ModellingScope:
    return ModellingScope(
        project_id=project_id,
        branch=branch,
        snapshot=snapshot
        or DatamodelSnapshotRef(
            commit_sha="a" * 40, closure_sha256=modelling_base().closure_sha256
        ),
        configuration_sha256=configuration_sha256,
    )


def modelling_evidence(
    *,
    sources: tuple[SourceDocument, ...] | None = None,
    reference_materials: tuple[SourceDocument, ...] = (),
    corpus_search_policy: CorpusSearchPolicy | None = None,
    annotation_sources: tuple[AnnotationSourceInput, ...] = (),
) -> ModellingEvidence:
    return ModellingEvidence(
        sources=sources
        if sources is not None
        else (
            source_document("s1", "Alice petitioned."),
            source_document("s2", "Bob petitioned."),
        ),
        reference_materials=reference_materials,
        corpus_search_policy=corpus_search_policy,
        annotation_sources=annotation_sources,
    )


def modelling_reuse(
    *,
    example_groups: tuple[AcceptedExampleGroup, ...] = (),
    selected_cqs: SelectedCQs | None = None,
    selected_annotations: tuple[SelectedSourceAnnotation, ...] = (),
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = (),
) -> ModellingReuse:
    return ModellingReuse(
        example_groups=example_groups,
        selected_cqs=selected_cqs,
        selected_annotations=selected_annotations,
        selected_artifacts=selected_artifacts,
    )


def modelling_context(
    *,
    knowledge_config: KnowledgeConfig | None = None,
    context_choice: WorkflowContextChoice | None = None,
    guidelines: str = "",
    context_text: str = "Petition is a class in the pinned module.",
    index_identity_sha256: str = "d" * 64,
) -> ModellingContext:
    return ModellingContext(
        knowledge_config=knowledge_config,
        context_choice=context_choice,
        guidelines=guidelines,
        context_text=context_text,
        index_identity_sha256=index_identity_sha256,
    )


def modelling_instruction(
    *,
    intent: str = "Model petitioners in both documents.",
    correction: str | None = None,
    prior_proposal: PriorModellingProposal | None = None,
    evidence: EvidenceRequirements = EvidenceRequirements(),
) -> ModellingInstruction:
    return ModellingInstruction(
        intent=intent,
        correction=correction,
        prior_proposal=prior_proposal,
        evidence=evidence,
    )


def modelling_target(
    *,
    base: ValidationInput | None = None,
    target_module_id: str = "own",
    shape_modules: tuple[RdfInput, ...] = (),
    edit: DraftEditScope | None = None,
) -> ModellingTarget:
    return ModellingTarget(
        base=base or modelling_base(),
        target_module_id=target_module_id,
        shape_modules=shape_modules,
        edit=edit
        if edit is not None
        else DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(EX,),
            target_shapes_path="own-shapes.ttl",
            target_cqs_path="own-cqs.json",
        ),
    )


def modelling_execution(
    *,
    selection: CompletionSelection | None = None,
    temperature: float | None = None,
    tool_mode: Literal["native", "emulated"] = "native",
    limits: RunLimits | None = None,
) -> ModellingExecution:
    return ModellingExecution(
        selection=selection or CompletionSelection(provider="test", model="test"),
        temperature=temperature,
        tool_mode=tool_mode,
        limits=limits
        if limits is not None
        else RunLimits(feedback_limit=0, request_token_budget=100_000),
    )


def modelling_inputs(
    *,
    scope: ModellingScope | None = None,
    evidence: ModellingEvidence | None = None,
    reuse: ModellingReuse | None = None,
    context: ModellingContext | None = None,
    instruction: ModellingInstruction | None = None,
    target: ModellingTarget | None = None,
    execution: ModellingExecution | None = None,
) -> ModellingInput:
    target = target or modelling_target()
    return ModellingInput(
        scope=scope
        or modelling_scope(
            snapshot=DatamodelSnapshotRef(
                commit_sha="a" * 40, closure_sha256=target.base.closure_sha256
            )
        ),
        evidence=evidence or modelling_evidence(),
        reuse=reuse or modelling_reuse(),
        context=context or modelling_context(),
        instruction=instruction or modelling_instruction(),
        target=target,
        execution=execution or modelling_execution(),
    )


def search_prepared(
    *,
    model: bool = False,
    search_stage: Literal["plan", "model"] = "plan",
) -> PreparedModellingRun:
    """A CQ or composed model run with one installed scoped search tool."""
    release = release_inputs() if model else None
    base = release.target.base if release is not None else modelling_base()
    assert base.manifest_json is not None
    owner = ModuleOwnership(
        module_id="own",
        ontology_iri=EX + "ontology",
        repository="HisQu/test",
        path="own.ttl",
        owned_namespaces=(EX,),
    )
    knowledge_config = KnowledgeConfig(modules=(owner,))
    knowledge = knowledge_from_frozen_inputs(
        SnapshotManifest.model_validate_json(base.manifest_json),
        base.modules,
        knowledge_config,
        token_budget=100_000,
    )
    recipe = yaml.safe_load(
        bundled_modelling_prompt() if model else bundled_cq_prompt()
    )
    if search_stage == "model" and not model:
        raise ValueError("model-stage search requires a composed model recipe")
    recipe["stages"][1 if search_stage == "model" else 0]["tools"] = ["corpus_search"]
    inputs = modelling_inputs(
        target=modelling_target(
            base=base, shape_modules=release.target.shape_modules if release else ()
        ),
        scope=release.scope if release is not None else None,
        context=modelling_context(
            knowledge_config=knowledge_config,
            index_identity_sha256=knowledge.index.identity_sha256,
            context_text=knowledge.context.text,
        ),
        evidence=modelling_evidence(corpus_search_policy=CorpusSearchPolicy()),
    )
    return prepare_modelling(
        inputs,
        prompt_yaml=yaml.safe_dump(recipe, sort_keys=False),
        source=SOURCE,
    )


async def search_output(
    *,
    model: bool = False,
    search_stage: Literal["plan", "model"] = "plan",
) -> tuple[PreparedModellingRun, ModellingOutput, SourceDocument]:
    """Execute a scripted search and retain its normal typed stage transcript."""
    prepared = search_prepared(model=model, search_stage=search_stage)
    discovered = source_document("discovered", "Alice appears in another petition.")
    policy = prepared.inputs.evidence.corpus_search_policy
    assert policy is not None

    async def search(query: str, limit: int) -> SearchReceipt:
        assert (query, limit) == ("Alice", policy.default_results)
        return SearchReceipt(
            project_id="rg",
            corpus_id="corpus",
            query=query,
            normalized_query=policy.normalized_query(query),
            limit=limit,
            visibility_version=3,
            candidate_count=1,
            candidate_cap=policy.candidate_cap,
            incomplete=False,
            hits=(SearchHit(source=discovered, score=1.25),),
        )

    cited_model = json.loads(model_response()) if model else None
    if cited_model is not None:
        cited_model["evidence"][0].update(
            source_id=discovered.source_id,
            segment_id="all",
            start=0,
            end=5,
            quote="Alice",
        )
    search_call = Message(
        role="assistant",
        tool_calls=(
            ToolCall(
                id="find",
                name="corpus_search",
                arguments={"query": "Alice"},
            ),
        ),
    )
    if model:
        messages = [
            Message(role="assistant", content=plan_response()),
            Message(role="assistant", content=json.dumps(cited_model)),
        ]
        messages.insert(1 if search_stage == "model" else 0, search_call)
    else:
        messages = [search_call, Message(role="assistant", content=cq_response())]
    replies = [CompletionResponse(message=message) for message in messages]
    async with CompletionService(MockAdapter(replies)) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            tool_context=rebuild_modelling_tool_context(prepared),
            corpus_search=search,
            bounded_executor=run_bounded,
        )
    assert result.status == "proposed"
    return prepared, encode_modelling_result(prepared, result), discovered


def release_inputs(*, linked: bool = False) -> ModellingInput:
    """Synthetic pinned shape/CQ closure shared by draft and release contract tests."""
    base = modelling_base()
    own_shape = f"@prefix own: <{EX}> . @prefix sh: <http://www.w3.org/ns/shacl#> . own:BaseShape a sh:NodeShape ; sh:targetClass own:Petition .".encode()
    import_shape = (
        b"<https://external.test/Shape> a <http://www.w3.org/ns/shacl#NodeShape> ."
    )
    shapes = (
        RdfInput("own-shapes.ttl", own_shape, digest(own_shape)),
        RdfInput("import-shapes.ttl", import_shape, digest(import_shape)),
    )

    def catalogue(module: str) -> ContentInput:
        content = json.dumps(
            {
                "schema_version": 1,
                "module_id": module,
                "cqs": [asdict(cq) for cq in base.cqs if cq.module_id == module],
            }
        ).encode()
        return ContentInput(f"{module}-cqs.json", content, digest(content))

    catalogues = {module: catalogue(module) for module in ("own", "imported")}
    source_by_path = {item.path: item for item in base.modules}
    source_by_path.update({item.path: item for item in shapes})
    source_by_path.update({item.path: item for item in catalogues.values()})

    def pin(path: str) -> dict[str, str]:
        item = source_by_path[path]
        return {
            "repository": "HisQu/test",
            "commit_sha": "a" * 40,
            "path": path,
            "sha256": item.sha256,
            "blob_sha": git_blob_sha(item.content),
        }

    manifest_payload = {
        "root_module_ids": ["own", "imported"],
        "import_edges": [],
        "modules": [
            {
                "module_id": module,
                "ontology_iri": iri,
                "declaration_present": True,
                "tbox": pin(tbox),
                "artifacts": [
                    {"role": "shapes", "source": pin(shape)},
                    {"role": "cqs", "source": pin(cqs)},
                ],
            }
            for module, iri, tbox, shape, cqs in (
                ("own", EX + "ontology", "own.ttl", "own-shapes.ttl", "own-cqs.json"),
                (
                    "imported",
                    "https://external.test/ontology",
                    "imported.ttl",
                    "import-shapes.ttl",
                    "imported-cqs.json",
                ),
            )
        ],
    }
    if linked:
        linked_url = "https://linked.test/ontology"
        linked_bytes = (
            b"<https://linked.test/Term> a <http://www.w3.org/2002/07/owl#Class> .\n"
        )
        manifest_payload.update(
            {
                "schema_version": 2,
                "linked_data": {
                    "policy": {},
                    "discovery_version": "test",
                    "canonicalizer": "test",
                    "documents": [
                        {
                            "requested_url": linked_url,
                            "final_url": linked_url,
                            "media_type": "text/turtle",
                            "rdf_format": "turtle",
                            "raw_sha256": digest(linked_bytes),
                            "canonical_sha256": digest(linked_bytes),
                            "ontology_iris": [],
                        }
                    ],
                    "resolutions": [],
                },
            }
        )
        base = replace(
            base,
            modules=(
                *base.modules,
                RdfInput(linked_url, linked_bytes, digest(linked_bytes)),
            ),
        )
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest_payload))
    base = replace(
        base,
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode(),
        shapes=shapes[0],
        cq_catalogues=catalogues,
    )
    return modelling_inputs(target=modelling_target(base=base, shape_modules=shapes))


def plan_response() -> str:
    return json.dumps(
        {
            "summary": "The documents name petitioners, but the model is a proposal.",
            "questions": [
                {
                    "id": "q1",
                    "question": "Who petitioned?",
                    "rationale": "The intent asks for petitioners.",
                }
            ],
        }
    )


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
        "queries": [
            {
                "question_id": "q1",
                "query": f"ASK {{ ?p <{EX}petitioner> ?who }}",
            }
        ],
        "evidence": [
            {
                "subject_iri": EX + "p1",
                "predicate_iri": EX + "petitioner",
                "object": {"kind": "uri", "value": EX + "alice"},
                "source_id": "s1",
                "segment_id": "all",
                "start": 0,
                "end": 5,
                "quote": "Alice",
                "basis": "explicit",
            }
        ],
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
    recipe = {
        "schema_version": 2,
        "id": f"{kind}_only_test",
        "stages": [artifact_stage(kind)],
    }
    return yaml.safe_dump(recipe, sort_keys=False, allow_unicode=True)


def artifact_stage(kind: str) -> dict[str, object]:
    """Copy one bundled stage with its shared text resolved by the prompt owner."""
    from datamodel_workflow.generation.prompts import (
        bundled_artifact_stages_prompt,
        expanded_stage_messages,
        parse_prompt_set,
    )

    prompt = parse_prompt_set(bundled_artifact_stages_prompt())
    stage = next(item for item in prompt.stages if item.id == kind)
    return stage.model_copy(
        update={
            "messages": expanded_stage_messages(prompt, stage.id),
        }
    ).model_dump(mode="json")


def verification_recipe() -> str:
    """Installed composed checker recipe with four paid proposal stages."""
    from datamodel_workflow.generation.prompts import bundled_modelling_prompt
    from datamodel_workflow.generation.starters import build_starters

    starter = next(
        item
        for item in build_starters(SOURCE, bundled_modelling_prompt())
        if item.id == "rg_cq_shacl_verification_v1"
    )
    return yaml.safe_dump(
        starter.prompt_set.model_dump(mode="json"), sort_keys=False, allow_unicode=True
    )


def assessment_recipe() -> str:
    """Installed cited assessment recipe over the exact offline checker result."""
    from datamodel_workflow.generation.prompts import bundled_modelling_prompt
    from datamodel_workflow.generation.starters import build_starters

    starter = next(
        item
        for item in build_starters(SOURCE, bundled_modelling_prompt())
        if item.id == "rg_cq_shacl_assessment_v1"
    )
    return yaml.safe_dump(
        starter.prompt_set.model_dump(mode="json"), sort_keys=False, allow_unicode=True
    )


def assessment_response(
    *,
    input_name: str = "artifact",
    pointer: str = "/summary",
    quote: str = "Add a petitioner relation",
    severity: str = "concern",
) -> str:
    return json.dumps(
        {
            "summary": "The draft needs human review.",
            "findings": [
                {
                    "severity": severity,
                    "observation": "The proposal leaves a question for the historian.",
                    "rationale": "The cited draft text requires interpretation.",
                    "citations": [
                        {"input": input_name, "pointer": pointer, "quote": quote}
                    ],
                }
            ],
        }
    )


def typed_modelling_recipe(*, terminal_plan: str = "replan") -> str:
    """Four-stage user recipe with explicit plan and prior-model bindings."""
    from datamodel_workflow.generation.prompts import bundled_modelling_prompt

    recipe = yaml.safe_load(bundled_modelling_prompt())
    first, model = recipe["stages"]
    model["id"] = "model_a"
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
    return {
        "id": identifier,
        "question": text,
        "rationale": "Research reason",
        "scope": "document",
    }
