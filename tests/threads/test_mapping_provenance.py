"""A mapped extraction records its real recipe and source, without a provider."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from copy import deepcopy
from datetime import UTC, datetime

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF, RDFS

from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe, map_source
from datamodel_workflow.datamodel_snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.extraction.candidate import prepare_mapping_candidate
from datamodel_workflow.extraction.engine import check_extraction_proposal
from datamodel_workflow.extraction.output import encode_extraction_result
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.threads.event_provenance import (
    ThreadDraftEvents,
    thread_draft_events_input,
)
from datamodel_workflow.threads.models import Draft
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.threads.repository import ThreadRepository
from tests.support.extraction import extraction_contract, extraction_source
from tests.support.threads import stored_preparation, thread_record


def _item(item_id, kind, body, sequence):
    return stored_item(
        ThreadRepository.item_document(
            "mapped",
            item_id,
            sequence,
            kind,
            body,
            datetime(2026, 9, 30, tzinfo=UTC),
        )
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("pinned", [False, True])
async def test_mapped_event_projects_frozen_recipe_and_rejects_relabelled_identity(
    monkeypatch, pinned
):
    source = extraction_source()
    recipe = MappingRecipe(
        recipe_id="person-name",
        revision="v1",
        subject_namespace="urn:person/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="Each record names a person.",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri=str(RDFS.label),
                rationale="The record supplies the person's name.",
            ),
        ),
    )
    content = recipe.model_dump_json().encode()
    origin = (
        PinnedSource(
            repository="test/project",
            commit_sha="a" * 40,
            path="recipes/person.json",
            content=content,
            expected_blob_sha=git_blob_sha(content),
        )
        if pinned
        else None
    )
    prepared = prepare_extraction(
        prepare_mapping_candidate(
            extraction_contract(), recipe.sha256, recipe_source=origin
        ),
        source=source,
        intent="Map the authored name field.",
        selection=None,
        mapping_recipe=recipe,
    )
    result = await check_extraction_proposal(
        prepared, map_source(recipe, source), bounded_executor=run_bounded
    )
    assert result.report.valid, result.report.issues
    content = encode_extraction_result(prepared, result).model_dump(mode="json")
    attempt = make_attempt(prepared, ("initial",)).model_copy(
        update={"attempt_id": "attempt"}
    )
    body = {
        **attempt.model_dump(mode="json"),
        "kind": "extraction",
        "input_sha256": prepared.input_sha256,
        "candidate_sha256": prepared.candidate.candidate_sha256,
        "source_document": prepared.source.document.model_dump(mode="json"),
        "prepared": stored_preparation(prepared).model_dump(mode="json"),
    }
    assert not any(name in body for name in ("prompt", "model_id", "connection_id"))
    assert body["mapping_recipe"] == {
        "artifact_id": recipe.recipe_id,
        "revision": recipe.sha256,
    }
    history = ThreadDraftEvents(
        thread_record(
            thread_id="mapped",
            project_id="test",
            owner_id="alice",
            task="extraction",
            documents=(source.document,),
        ),
        (
            _item(
                "draft",
                "draft",
                Draft(attempt_id="attempt", revision=1, content=content).model_dump(
                    mode="json"
                ),
                2,
            ),
        ),
        _item("attempt", "attempt", body, 1),
        prepared,
    )

    def forbidden(*_args, **_kwargs):
        raise AssertionError(
            "Recorded provenance cannot consult current checker or mapping implementation."
        )

    monkeypatch.setattr(
        "datamodel_workflow.extraction.candidate.verify_candidate", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.validation.identity.report_identity", forbidden
    )
    projected = thread_draft_events_input(history)
    assert thread_draft_events_input(history) == projected
    graph = Graph().parse(data=projected.content, format="nt")
    software = next(graph.subjects(RDF.type, PROV.SoftwareAgent))
    assert (software, DCTERMS.identifier, Literal("mapping-v1")) in graph
    assert list(graph.triples((None, PROV.hadPlan, None)))
    assert not list(graph.subjects(RDF.type, PROV.Person))
    assert b"Map the authored name field" not in projected.content
    if origin is not None:
        identifier = Literal(
            f"{origin.repository}/{origin.path}@{origin.commit_sha}#{recipe.sha256}"
        )
        recipe_source_entity = next(graph.subjects(DCTERMS.identifier, identifier))
        assert list(graph.subjects(PROV.wasDerivedFrom, recipe_source_entity))
    changed = deepcopy(body)
    changed["mapping_recipe"]["revision"] = "0" * 64
    with pytest.raises(IntegrityViolation) as rejection:
        thread_draft_events_input(
            ThreadDraftEvents(
                history.thread,
                history.drafts,
                _item("attempt", "attempt", changed, 1),
                prepared,
            )
        )
    assert rejection.value.code == "integrity_violation"
    changed_prepared = prepared.model_copy(
        update={
            "mapping_recipe": recipe.model_copy(
                update={"class_rationale": "A different semantic decision."}
            )
        }
    )
    with pytest.raises(IntegrityViolation) as rejection:
        thread_draft_events_input(
            ThreadDraftEvents(
                history.thread, history.drafts, history.attempt, changed_prepared
            )
        )
    assert rejection.value.code == "integrity_violation"
