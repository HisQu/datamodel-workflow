"""The application adapter passes use-case limits into the pure draft engine."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactRequest,
    ModuleRequest,
    SourceRequest,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.runtime import extraction as runtime
from datamodel_workflow.extraction.config import ExtractionConfig
from datamodel_workflow.threads.config import WorkflowConfig
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.validation.models import ValidationPolicy
from tests.support.extraction import PROMPT, extraction_contract, extraction_source


@pytest.mark.asyncio
async def test_runtime_uses_configured_checker_and_run_limits(monkeypatch):
    contract = extraction_contract()
    assert contract.shapes is not None
    source = SourceRequest("HisQu/test", "commit", "a" * 40, "core.ttl")
    catalog = SnapshotCatalog(
        root_module_ids=("core",),
        modules=(
            ModuleRequest(
                "core",
                "https://example.test/core",
                source,
                (
                    ArtifactRequest(
                        "shapes",
                        SourceRequest(
                            "HisQu/test",
                            "commit",
                            "a" * 40,
                            "shapes.ttl",
                        ),
                    ),
                    ArtifactRequest(
                        "cqs",
                        SourceRequest(
                            "HisQu/test",
                            "commit",
                            "a" * 40,
                            "cqs.json",
                        ),
                    ),
                ),
            ),
        ),
    )
    config = ExtractionConfig(
        prompt_source=SourceRequest(
            "HisQu/test", "commit", "a" * 40, "prompts/extract.yaml"
        ),
        policy=ValidationPolicy(
            scope="document", require_shapes=True, max_seconds=17.0, max_triples=4321
        ),
        feedback_limit=1,
        max_total_provider_calls=2,
        max_total_estimated_tokens=57000,
        deadline_seconds=79.0,
    )
    settings = ApplicationSettings(
        snapshot_catalog=catalog,
        workflow=WorkflowConfig(extraction=config),
    )
    assert runtime.extraction_reasons(settings) == []
    scope = ThreadScope(project_id=settings.project.project_id, owner_id="reviewer")
    calls: dict[str, object] = {}

    class Resolver:
        def __init__(self, _source, *, bounded_executor):
            self.source = SimpleNamespace(
                read_pinned_file=lambda *_args: SimpleNamespace(
                    content=PROMPT.encode("utf-8"),
                )
            )

        def resolve(self, **_kwargs):
            return SimpleNamespace(build=object())

    def artifacts(_resolver, _build, *, policy):
        calls["policy"] = policy
        return SimpleNamespace(
            base=replace(contract, shapes=None, policy=policy),
            shapes=(contract.shapes,),
            guidelines="",
        )

    def bounded(function, args, *, kwargs, seconds, label):
        calls["bounded"] = (seconds, label, kwargs["max_triples"])
        return function(*args, **kwargs)

    async def loaded(_document_id, _scope, _settings):
        source_document = extraction_source()
        return source_document.document, (source_document.text,)

    monkeypatch.setattr(runtime, "get_snapshot_source", lambda: object())
    monkeypatch.setattr(runtime, "SnapshotResolver", Resolver)
    monkeypatch.setattr(runtime, "load_snapshot_artifacts", artifacts)
    monkeypatch.setattr(runtime, "run_bounded", bounded)
    monkeypatch.setattr(runtime, "load_thread_document", loaded)
    candidate = await runtime.prepare_extraction_candidate(settings, scope)
    assert candidate.authority == "draft"
    assert calls["policy"] == config.policy
    assert calls["bounded"] == (17.0, "extraction SHACL union", 4321)
    prepared = await runtime.prepare_extraction_request(
        settings,
        scope,
        candidate,
        "record-1",
        "Extract named people.",
        CompletionSelection(provider="test", model="test"),
    )
    assert prepared.candidate.candidate_sha256 == candidate.candidate_sha256
    assert prepared.feedback_limit == 1
    assert prepared.max_total_provider_calls == 2
    assert prepared.max_total_estimated_tokens == 57000
    assert prepared.deadline_seconds == 79.0


def test_missing_core_artifacts_have_configured_readiness_reason():
    settings = ApplicationSettings(workflow=WorkflowConfig())
    assert runtime.extraction_reasons(settings) == [
        "core_snapshot_unconfigured",
        "extraction_unconfigured",
    ]


def test_extraction_deadline_must_fit_worker_timeout():
    config = ExtractionConfig(
        prompt_source=SourceRequest(
            "HisQu/test", "commit", "a" * 40, "prompts/extract.yaml"
        ),
        deadline_seconds=80,
    )
    with pytest.raises(ValidationError) as failure:
        WorkflowConfig(extraction=config, worker=WorkerPolicy(run_timeout_seconds=60))
    assert [(error["type"], error["loc"]) for error in failure.value.errors()] == [
        ("value_error", ())
    ]
    assert config.deadline_seconds == 80
