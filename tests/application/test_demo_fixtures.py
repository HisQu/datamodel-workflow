"""Fictional scripts use actual pinned sources and the production checker/runner."""

from __future__ import annotations

import pytest

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.precheck import precheck_proposal
from datamodel_workflow.extraction.release import AcceptancePolicy, ProvenanceMapping
from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.pipeline.context import prepare
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.provenance.recorded_events import PROVENANCE_SERIALIZER_SHA256
from datamodel_workflow.runtime import pipeline_context
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.demo import (
    DEMO_USER_ID,
    NAMESPACE,
    REPOSITORY,
    _render_demo_replies,
    prepare_demo_sources,
    scripted_completion,
)
from datamodel_workflow.runtime.demo_sources.git import LocalGitSnapshotSource
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.runtime.settings.application import load_application_settings
from datamodel_workflow.runtime.snapshots import load_snapshot_artifacts
from datamodel_workflow.datamodel.validation.models import ValidationPolicy
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from tests.support.snapshots import cache, no_linked_data


def _source(identity="alice", name="Alice"):
    text = f"{name} is a person."
    document = document_reference(
        project_id="fictional-demo",
        corpus_id="fictional-demo",
        document_id=identity,
        revision="1",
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


def _installed(tmp_path, monkeypatch):
    root = tmp_path / "sources"
    settings = load_application_settings(
        overrides=prepare_demo_sources(root), config_files=[], environ={}
    )
    monkeypatch.setenv("DMW_DEMO_ROOT", str(root))
    reader = LocalGitSnapshotSource(cache(), root, REPOSITORY)
    resolver = SnapshotResolver(
        reader,
        content_store=reader.cache,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    return settings, reader, resolver


def test_installed_fixture_sources_are_actual_git_authorities(tmp_path, monkeypatch):
    settings, reader, resolver = _installed(tmp_path, monkeypatch)
    catalog = settings.snapshot_catalog
    resolution = resolver.resolve(
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    commit = reader.resolve_ref(REPOSITORY, "branch", "main").commit_sha
    assert all(ref.commit_sha == commit for ref in resolution.refs)
    assert resolution.build.manifest.root_module_ids == ("fictional",)
    assert {module.module_id for module in resolution.build.manifest.modules} == {
        "fictional",
        "provenance",
    }
    assert resolution.build.manifest.import_edges
    assert settings.workflow.publication_repository == REPOSITORY
    assert settings.workflow.prompt_write_branch == "main"
    for request in settings.workflow.recipe_sources:
        assert request.ref_name == commit
        pinned = reader.read_pinned_file(REPOSITORY, commit, request.path)
        recipe = load_recipe(
            pinned.content.decode(),
            PromptSource(
                repository=REPOSITORY,
                commit_sha=commit,
                path=request.path,
                scope="default",
            ),
        )
        assert recipe.source.commit_sha == commit
    extraction = settings.workflow.extraction
    policy = reader.read_pinned_file(
        REPOSITORY, commit, extraction.acceptance_policy_source.path
    )
    assert AcceptancePolicy.model_validate_json(policy.content).mode == "reviewed_only"
    mapping = reader.read_pinned_file(
        REPOSITORY, commit, extraction.provenance_mapping_source.path
    )
    assert (
        ProvenanceMapping.model_validate_json(mapping.content).serializer_sha256
        == PROVENANCE_SERIALIZER_SHA256
    )
    authored_mapping = MappingRecipe.model_validate_json(
        reader.read_pinned_file(REPOSITORY, commit, "mapping.json").content
    )
    assert authored_mapping.class_iri == NAMESPACE + "Person"
    assert authored_mapping.class_evidence_segment_id == "person"
    source = _source()
    model = ModelProposal.model_validate_json(
        _render_demo_replies(("model",), source)[0]
    )
    assert (
        model.tbox.encode()
        == reader.read_pinned_file(REPOSITORY, commit, "fictional.ttl").content
    )
    assert (
        model.shapes.encode()
        == reader.read_pinned_file(REPOSITORY, commit, "shapes.ttl").content
    )
    # Mutable worktree bytes cannot change a scripted response under this pin.
    (tmp_path / "sources" / "fictional.ttl").write_text("changed current bytes")
    assert (
        ModelProposal.model_validate_json(_render_demo_replies(("model",), source)[0])
        == model
    )


@pytest.mark.parametrize(
    "identity,name,valid",
    [
        ("alice", "Alice", True),
        ("bruno", "Bruno", True),
        ("invalid-extraction", "Alice", False),
    ],
)
def test_extraction_scripts_have_exact_class_and_name_evidence(
    tmp_path, monkeypatch, identity, name, valid
):
    settings, _, resolver = _installed(tmp_path, monkeypatch)
    catalog = settings.snapshot_catalog
    resolution = resolver.resolve(
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=catalog.linked_data,
    )
    artifacts = load_snapshot_artifacts(
        resolver, resolution.build, policy=ValidationPolicy()
    )
    source = _source(identity, name)
    proposal = ExtractionProposal.model_validate_json(
        _render_demo_replies(("extract",), source)[0]
    )
    issues = precheck_proposal(proposal, source, artifacts.base.modules, 100_000)
    assert (not issues) == valid
    assert len(proposal.evidence) == 2
    assert all(
        item.quote == source.text[item.start : item.end] for item in proposal.evidence
    )
    assert proposal.evidence[0].object.value == NAMESPACE + "Person"
    assert proposal.evidence[0].subject_iri == NAMESPACE + "people/" + identity
    if not valid:
        assert "unknown_property" in {issue.code for issue in issues}


@pytest.mark.asyncio
async def test_personal_model_copy_runs_frozen_demo_checks_without_approval(
    tmp_path, monkeypatch
):
    settings, reader, _ = _installed(tmp_path, monkeypatch)
    monkeypatch.setattr(pipeline_context, "get_snapshot_source", lambda: reader)

    source = _source()
    scope = ThreadScope(project_id="fictional-demo", owner_id=str(DEMO_USER_ID))
    snapshot, providers = await pipeline_context.build_context(
        settings,
        scope,
        (source,),
        intent="Describe the fictional person",
        context_choice=WorkflowContextChoice(example_count=0),
    )
    request = settings.workflow.modelling.prompt_source
    recipe = load_recipe(
        reader.read_pinned_file(
            REPOSITORY, request.ref_name, request.path
        ).content.decode(),
        PromptSource(
            repository=REPOSITORY,
            commit_sha=request.ref_name,
            path=request.path,
            scope="default",
        ),
    ).model_copy(update={"id": "authored-personal-copy"})
    prepared = await prepare(
        recipe,
        (source,),
        {},
        None,
        scope,
        snapshot,
        CompletionSelection(provider="test", model="test"),
        RunLimits.from_model(settings.workflow),
        providers,
        registry=REGISTRY,
    )
    assert prepared.steps[0].context["guidelines"]["label_classes"] == {
        "Person": NAMESPACE + "Person"
    }
    checkpoints = []

    async def save(checkpoint):
        checkpoints.append(checkpoint)

    service = scripted_completion(prepared)
    async with service:
        result = await run(
            prepared,
            RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded),
                save,
            ),
        )
    assert result.status == "paused", [checkpoint.report for checkpoint in checkpoints]
    assert [checkpoint.step_id for checkpoint in checkpoints] == [
        "annotate",
        "plan",
        "turtle",
    ]
    assert all(checkpoint.report.valid for checkpoint in checkpoints)
    # Mode A has no authored assertion-selection policy: checking the supplied
    # spans does not imply complete evidence coverage or a scientific review.
    assert checkpoints[-1].check_evidence.evidence_coverage_assessed is False
    assert checkpoints[-1].check_evidence.dataset_report is not None
    assert not any(checkpoint.action is not None for checkpoint in checkpoints)
