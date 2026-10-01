"""Installed modelling runtime fixture reused by integration tests."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
import yaml

import datamodel_workflow.runtime.modelling as runtime
from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactRequest,
    ModuleRequest,
    SourceRequest,
)
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.config import ModellingConfig, WorkflowConfig
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.snapshots import cached_resolver

COMMIT = "a" * 40
IRI = "https://example.test/model#"


def pinned_source(path: str, text: str) -> PinnedSource:
    content = text.encode("utf-8")
    return PinnedSource(
        repository="owner/model",
        commit_sha=COMMIT,
        path=path,
        content=content,
        expected_blob_sha=git_blob_sha(content),
    )


def modelling_runtime_fixture(
    monkeypatch: pytest.MonkeyPatch,
    *,
    prompt_tools: bool = False,
    similar_examples: bool = False,
    annotate: bool = False,
    target_shapes_path: str = "shapes.ttl",
    target_cqs_path: str | None = None,
    core_only: bool = False,
    personal_prompt: str | None = None,
    guidelines_text: str | None = None,
):
    tbox = pinned_source(
        "core.ttl",
        (
            f"@prefix m: <{IRI}> . "
            "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
            'm: a owl:Ontology . m:Person a owl:Class ; rdfs:label "Person" .'
        ),
    )
    shapes = pinned_source("shapes.ttl", "@prefix sh: <http://www.w3.org/ns/shacl#> .")
    cqs = pinned_source(
        "cqs.json",
        json.dumps(
            {
                "schema_version": 1,
                "module_id": "core",
                "cqs": [],
            }
        ),
    )
    guidelines = pinned_source(
        "guidelines.md",
        guidelines_text
        if guidelines_text is not None
        else (
            "### Kategorie: Names\n#### Label: Person"
            if annotate or similar_examples
            else "Keep unresolved identity explicit."
        ),
    )
    artifacts = (
        ()
        if core_only
        else tuple(
            ArtifactSource(role=role, source=source)
            for role, source in (
                ("shapes", shapes),
                ("cqs", cqs),
                ("guidelines", guidelines),
            )
        )
    )
    build = build_snapshot(
        root_module_ids=("core",),
        modules=(
            ModuleSource(
                module_id="core", ontology_iri=IRI, tbox=tbox, artifacts=artifacts
            ),
        ),
    )
    prompt = bundled_modelling_prompt()
    if prompt_tools or annotate or similar_examples:
        parsed = yaml.safe_load(prompt)
        if prompt_tools or similar_examples:
            parsed["stages"][0]["tools"] = [
                *(["term_search"] if prompt_tools else []),
                *(["similar_examples"] if similar_examples else []),
            ]
        if annotate:
            parsed["stages"].insert(
                0, yaml.safe_load(bundled_annotation_prompt())["stages"][0]
            )
            parsed["stages"][1]["inputs"] = {"annotations": "annotate"}
            parsed["stages"][1]["messages"][-1]["template"] += "\n{input.annotations}"
        prompt = yaml.safe_dump(parsed)
    prompt_file = pinned_source("modelling.yaml", prompt)
    files = {item.path: item for item in (tbox, shapes, cqs, guidelines, prompt_file)}
    if personal_prompt is not None:
        personal = pinned_source(
            "prompts/personal/colleague/rg_modelling_v1.yaml", personal_prompt
        )
        files[personal.path] = personal

    resolver = cached_resolver(files.values())
    monkeypatch.setattr(
        resolver, "resolve", lambda **kwargs: SimpleNamespace(build=build)
    )
    monkeypatch.setattr(
        runtime, "SnapshotResolver", lambda source, *, bounded_executor: resolver
    )
    monkeypatch.setattr(runtime, "get_snapshot_source", lambda: None)

    async def load(identifiers, scope: ThreadScope, settings: ApplicationSettings):
        loaded = []
        for identifier in identifiers:
            parts = ("Header " + identifier, "Entry " + identifier)
            text = "\n".join(parts)
            loaded.append(
                (
                    document_reference(
                        project_id=scope.project_id,
                        corpus_id=settings.project.corpus_id,
                        document_id=identifier,
                        revision=utf8_sha256(text),
                        text=text,
                    ),
                    parts,
                )
            )
        return tuple(loaded)

    monkeypatch.setattr(runtime, "load_thread_documents", load)

    def source(path: str) -> SourceRequest:
        return SourceRequest("owner/model", "commit", COMMIT, path)

    settings = ApplicationSettings(
        snapshot_catalog=SnapshotCatalog(
            root_module_ids=("core",),
            modules=(
                ModuleRequest(
                    module_id="core",
                    ontology_iri=IRI,
                    tbox=source("core.ttl"),
                    artifacts=()
                    if core_only
                    else tuple(
                        ArtifactRequest(role, source(item.path))
                        for role, item in (
                            ("shapes", shapes),
                            ("cqs", cqs),
                            ("guidelines", guidelines),
                        )
                    ),
                ),
            ),
        ),
        workflow=WorkflowConfig(
            knowledge=KnowledgeConfig(
                modules=(
                    ModuleOwnership(
                        module_id="core",
                        ontology_iri=IRI,
                        repository="owner/model",
                        path="core.ttl",
                        owned_namespaces=(IRI,),
                    ),
                )
            ),
            modelling=ModellingConfig(
                target_module_id="core",
                target_shapes_path=target_shapes_path,
                target_cqs_path=target_cqs_path,
                prompt_source=source("modelling.yaml"),
                example_task="annotation" if similar_examples else None,
            ),
        ),
    )
    return settings, build
