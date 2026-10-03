"""A plain request becomes traceable proposals without changing reviewed oracles."""

from dataclasses import replace

import pytest

from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.core.completion import CompletionResponse, Message
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.prompts import PromptMessage, PromptSource
from datamodel_workflow.datamodel.design.checking import (
    DraftEditScope,
    EvidenceRequirements,
)
from datamodel_workflow.datamodel.design.model_checks import check_candidate
from datamodel_workflow.datamodel.design.proposals import (
    CQProposal,
    ModelProposal,
    PlanProposal,
    ProposedQuery,
    ProposedQuestion,
)
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.kinds.context import (
    InstructionContext,
    OntologyContext,
    SourcesContext,
)
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    ValidationInput,
)

OWN = "https://example.test/"
TBOX = f"<{OWN}Person> a <http://www.w3.org/2002/07/owl#Class> ."
ABOX = f"<{OWN}alice> a <{OWN}Person> ."


def rdf(path, text):
    return RdfInput(path, text.encode(), utf8_sha256(text))


def base_contract():
    return ValidationInput(
        closure_sha256="a" * 64,
        modules=(rdf("own.ttl", TBOX),),
        abox=rdf("base.ttl", ABOX),
    )


def proposals():
    question = ProposedQuestion(
        id="petitioner",
        question="Who submitted a petition?",
        rationale="Identify petitioners requested by the historian",
    )
    plan = PlanProposal(
        summary="Propose an owned Petition class", questions=(question,)
    )
    model = ModelProposal(
        summary="Design proposal for the request",
        tbox=TBOX + f" <{OWN}Petition> a <http://www.w3.org/2002/07/owl#Class> .",
        abox=f"<{OWN}p1> a <{OWN}Petition> .",
        shapes="",
        queries=(
            ProposedQuery(
                question_id=question.id, query=f"ASK {{ ?p a <{OWN}Petition> }}"
            ),
        ),
    )
    return CQProposal(questions=(question,)), plan, model


class Replies:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    def validate_request(self, request):
        pass

    def estimate_tokens(self, messages):
        return 1

    async def complete(self, request):
        self.requests.append(request)
        return CompletionResponse(
            message=Message(role="assistant", content=next(self.replies))
        )

    async def __aexit__(self, *args):
        pass


@pytest.mark.asyncio
async def test_plain_request_without_saved_questions_keeps_request_and_design_links():
    request = "Who submitted petitions? Propose the design needed to answer this."
    cq, plan, model = proposals()
    text = "Alice submitted a petition."
    reference = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="document",
        revision="v1",
        text=text,
    )
    source = SourceDocument(
        source_id="source",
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
    edit = DraftEditScope(
        target_module_path="own.ttl",
        owned_namespaces=(OWN,),
        target_cqs_path="cqs.json",
    )
    contexts = {
        "sources": SourcesContext(documents=(source,)),
        "ontology": OntologyContext(
            base=base_contract(), edit=edit, target_module_id="own"
        ),
        "policy": EvidenceRequirements(),
        "instruction": InstructionContext(intent=request),
        "examples": {"groups": []},
        "guidelines": GuidelinesContext(text="", allowed_labels=()),
    }

    def provider(value):
        async def read(_):
            return (
                value.model_dump(mode="json") if hasattr(value, "model_dump") else value
            )

        return read

    recipe = Recipe(
        id="questions",
        source=PromptSource(
            repository="owner/model",
            commit_sha="a" * 40,
            path="recipe.yaml",
            scope="default",
        ),
        steps=(
            RecipeStep(
                id="cq",
                kind="cq",
                messages=(PromptMessage(role="user", template="{instruction}"),),
            ),
            RecipeStep(
                id="plan",
                kind="plan",
                inputs={"cqs": "cq"},
                messages=(
                    PromptMessage(role="user", template="{instruction}\n{input.cqs}"),
                ),
            ),
        ),
    )
    frozen = await prepare(
        recipe,
        (source,),
        {},
        None,
        ThreadScope(project_id="project", owner_id="historian"),
        DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="a" * 64),
        CompletionSelection(provider="test", model="mock"),
        RunLimits(),
        {name: provider(value) for name, value in contexts.items()},
        registry=REGISTRY,
    )
    replies = Replies((cq.model_dump_json(), plan.model_dump_json()))
    saved = []

    async def save(checkpoint):
        saved.append(checkpoint)

    completed = await run(
        frozen,
        RunPorts(REGISTRY, ProviderExecution(replies), StepServices(run_bounded), save),
    )
    assert completed.status == "complete" and not frozen.bound_inputs
    assert len(saved) == 2 and len(replies.requests) == 2
    assert request in replies.requests[0].messages[0].content
    assert saved[1].result.payload["questions"] == saved[0].result.payload["questions"]
    assert all(checkpoint.actor_mode == "software" for checkpoint in saved)
    checked = check_candidate(
        plan,
        model,
        base=base_contract(),
        sources=(source,),
        target_module_id="own",
        edit=edit,
        bounded_executor=run_bounded,
    )
    assert checked.contracts is not None
    proposed = checked.contracts.cqs[0]
    assert (
        proposed.cq_id.endswith(":petitioner") and proposed.execution.status == "passed"
    )
    assert proposed.comparison.status == "skipped"
    assert not checked.contracts.regressions


def test_generated_query_cannot_replace_reviewed_regression_to_make_it_pass():
    _, plan, model = proposals()
    reviewed = CompetencyQuestion(
        cq_id="reviewed",
        question="Is Person a declared class?",
        origin="reviewed-catalogue",
        revision="cq-v1",
        module_id="own",
        scope="document",
        query=f"ASK {{ <{OWN}Person> a <http://www.w3.org/2002/07/owl#Class> }}",
        expected=ExpectedAnswer("review-v1", ask=True),
        reviewed_revision="review-v1",
    )
    fixture = RegressionFixture(
        "accepted-example",
        rdf("accepted.ttl", ABOX),
        "accept-v1",
        {"reviewed": reviewed.expected},
    )
    base = replace(base_contract(), cqs=(reviewed,), accepted_examples=(fixture,))
    frozen = (reviewed, fixture, base.modules)
    # Removing the class makes the original accepted example fail its query.
    model = model.model_copy(
        update={
            "tbox_removals_nt": f"<{OWN}Person> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/2002/07/owl#Class> .\n",
            "tbox": f"<{OWN}Petition> a <http://www.w3.org/2002/07/owl#Class> .",
        }
    )
    checked = check_candidate(
        plan,
        model,
        base=base,
        sources=(),
        target_module_id="own",
        edit=DraftEditScope(
            target_module_path="own.ttl",
            owned_namespaces=(OWN,),
            target_cqs_path="cqs.json",
        ),
        bounded_executor=run_bounded,
    )
    assert checked.contracts is not None
    assert checked.contracts.cqs[0].comparison.status == "skipped"
    assert (base.cqs[0], base.accepted_examples[0], base.modules) == frozen
    assert checked.contracts.regressions[0].cqs[0].cq_id == "reviewed"
    assert checked.contracts.regressions[0].cqs[0].comparison.status == "failed"
    assert not checked.report.valid
