"""The installed recipes retain exact identities across corpus domains."""

import pytest

from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.extraction.release import release_identity
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import (
    EX,
    accept_result,
    model_response,
    plan_response,
    prepared,
    scripted_service,
    source_document,
)
from tests.support.extraction import extraction_source
from tests.support.extraction_release import extraction_proposal, release_fixture


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "project,corpus,identifier",
    [("rg", "rg", "10100001"), ("letters", "correspondence", "letter-A.17")],
)
@pytest.mark.parametrize("recipe", ["annotation", "ner_opa", "extraction"])
async def test_same_recipes_preserve_corpus_references(
    project, corpus, identifier, recipe
):
    template = extraction_source() if recipe == "extraction" else source_document()
    reference = template.document.model_copy(
        update={"project_id": project, "corpus_id": corpus, "document_id": identifier}
    )
    document = SourceDocument(
        source_id=template.source_id,
        document=reference,
        text=template.text,
        segments=tuple(
            segment.model_copy(update={"document": reference})
            for segment in template.segments
        ),
    )
    scope = ThreadScope(project_id=project, owner_id="alice")
    bound = {}
    context = None
    responses = ['Header:\nEntities: [Person: "Alice"]\nSubentries:']
    if recipe == "ner_opa":
        responses.extend([plan_response(), model_response()])
    elif recipe == "extraction":
        release = release_fixture()
        release = release.model_copy(
            update={
                "project_id": project,
                "pilot_members": (
                    release.pilot_members[0].model_copy(update={"source": reference}),
                ),
            }
        )
        release = release.model_copy(
            update={"release_sha256": release_identity(release)}
        )
        bound = {
            "external.model": REGISTRY.codec("release").encode(
                "release", release, StageReport(valid=True)
            )
        }
        context = OntologyContext(
            base=release.candidate.contract,
            edit=DraftEditScope(target_module_path="core.ttl", owned_namespaces=(EX,)),
            target_module_id="core",
        )
        responses = [extraction_proposal(document)]
    value = await prepared(
        REGISTRY,
        recipe,
        documents=(document,),
        scope=scope,
        bound_inputs=bound,
        context=context,
    )
    human = {
        "accept": HumanInput(
            step_id="accept",
            actor_id="alice",
            reason="Reviewed exact fixture",
            payload={"operation_id": "accept-fixture"},
        )
    }
    if recipe != "extraction":
        human["review"] = HumanInput(
            step_id="review",
            actor_id="alice",
            reason="Reviewed exact fixture",
            payload={"decision": "accept"},
        )
    saved = []

    async def save(checkpoint):
        saved.append(checkpoint)

    async with scripted_service(responses) as service:
        result = await run(
            value,
            RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded, accept=accept_result),
                save,
            ),
            human_inputs=human,
        )
    assert result.status == "complete", [(c.step_id, c.report) for c in saved]
    assert value.scope == scope and value.documents == (document,)
    assert value.steps[0].context["sources"]["documents"] == [
        document.model_dump(mode="json")
    ]
    assert all(checkpoint.report.valid for checkpoint in saved)
    assert saved[-1].result.reference.kind == "accepted"
    assert saved[-1].result.payload["actor_id"] == scope.owner_id
    assert saved[-1].calls_used == len(responses)
