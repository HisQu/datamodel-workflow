"""Verified module bytes, source ownership and full-context runtime binding."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256

import pytest

from tests.support.snapshots import cached_resolver

from datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from datamodel_workflow.datamodel_snapshots.models import (
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.knowledge.loading import (
    full_context_from_snapshot,
    knowledge_from_frozen_inputs,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.rdf import RdfInput

COMMIT = "a" * 40
IRI = "https://example.test/model#"


def _setup():
    content = (
        f"@prefix m: <{IRI}> .\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "m: a owl:Ontology .\n"
        'm:Event a owl:Class ; rdfs:label "Event" .\n'
    ).encode()
    pinned = PinnedSource(
        repository="owner/model",
        commit_sha=COMMIT,
        path="core.ttl",
        content=content,
        expected_blob_sha=git_blob_sha(content),
    )
    build = build_snapshot(
        root_module_ids=("core",),
        modules=(
            ModuleSource(
                module_id="core",
                ontology_iri=IRI,
                tbox=pinned,
            ),
        ),
    )
    config = KnowledgeConfig(
        modules=(
            ModuleOwnership(
                module_id="core",
                ontology_iri=IRI,
                repository="owner/model",
                path="core.ttl",
                owned_namespaces=(IRI,),
            ),
        )
    )
    return cached_resolver((pinned,)), build, config


def test_uses_verified_source_bytes_and_all_own_terms() -> None:
    resolver, build, config = _setup()
    context = full_context_from_snapshot(resolver, build, config, token_budget=1000)
    assert "Event" in context.text
    assert {term.term.iri for term in context.terms} == {IRI + "Event"}
    assert context.mode == "full"
    assert context.identity_sha256 != build.closure_sha256


def test_fails_on_missing_ownership_or_unapproved_truncation() -> None:
    resolver, build, config = _setup()
    accepted = full_context_from_snapshot(resolver, build, config, token_budget=1000)
    config_bytes = config.model_dump_json()
    with pytest.raises(InvalidRequest) as rejected:
        full_context_from_snapshot(resolver, build, config, token_budget=1)
    assert rejected.value.code == "knowledge.context.full_budget_exceeded"
    wrong = config.model_copy(
        update={
            "modules": (config.modules[0].model_copy(update={"path": "wrong.ttl"}),)
        }
    )
    assert wrong.modules[0].path != config.modules[0].path
    with pytest.raises(IntegrityViolation) as rejected:
        full_context_from_snapshot(resolver, build, wrong, token_budget=1000)
    assert rejected.value.code == "integrity_violation"
    assert config.model_dump_json() == config_bytes
    assert (
        full_context_from_snapshot(resolver, build, config, token_budget=1000)
        == accepted
    )


def test_ranked_context_uses_research_terms_from_generic_corpus() -> None:
    resolver, build, config = _setup()
    context = full_context_from_snapshot(
        resolver,
        build,
        config,
        token_budget=1000,
        mode="ranked",
        query_text="Which Event does this report describe?",
    )
    assert context.mode == "ranked"
    assert "Event" in context.text
    assert context.terms[0].reason == "label match"
    with pytest.raises(InvalidRequest) as rejected:
        full_context_from_snapshot(
            resolver,
            build,
            config,
            token_budget=1000,
            mode="ranked",
            query_text="unrelated terminology",
        )
    assert rejected.value.code == "knowledge.context.empty"
    assert (
        full_context_from_snapshot(
            resolver,
            build,
            config,
            token_budget=1000,
            mode="ranked",
            query_text="Which Event does this report describe?",
        )
        == context
    )


@pytest.mark.parametrize(
    "damage",
    [
        "duplicate_path",
        "missing_source",
        "content_hash",
        "extra_source",
        "invalid_turtle",
        "invalid_utf8",
    ],
)
def test_frozen_source_corruption_is_an_integrity_failure(damage):
    resolver, build, config = _setup()
    manifest = build.manifest
    module = manifest.modules[0]
    source = RdfInput(
        module.tbox.path, resolver.read_manifest_source(module.tbox), module.tbox.sha256
    )
    accepted = knowledge_from_frozen_inputs(
        manifest, (source,), config, token_budget=1000
    )
    damaged_manifest, sources = manifest, (source,)
    if damage == "duplicate_path":
        sources = (source, source)
    elif damage == "missing_source":
        sources = ()
    elif damage == "content_hash":
        sources = (replace(source, content=source.content + b"\n# edited bytes"),)
    elif damage == "extra_source":
        sources = (source, replace(source, path="unrecorded.ttl"))
    else:
        content = b"not Turtle {" if damage == "invalid_turtle" else b"\xff"
        changed = replace(source, content=content, sha256=sha256(content).hexdigest())
        changed_module = module.model_copy(
            update={"tbox": module.tbox.model_copy(update={"sha256": changed.sha256})}
        )
        damaged_manifest = manifest.model_copy(update={"modules": (changed_module,)})
        sources = (changed,)
    with pytest.raises(IntegrityViolation) as rejected:
        knowledge_from_frozen_inputs(
            damaged_manifest, sources, config, token_budget=1000
        )
    assert rejected.value.code == "integrity_violation"
    assert (
        knowledge_from_frozen_inputs(manifest, (source,), config, token_budget=1000)
        == accepted
    )


def test_full_context_with_no_owned_terms_is_an_integrity_failure():
    resolver, build, config = _setup()
    accepted = full_context_from_snapshot(resolver, build, config, token_budget=1000)
    empty_ownership = config.model_copy(update={"modules": ()})
    with pytest.raises(IntegrityViolation) as rejected:
        full_context_from_snapshot(resolver, build, empty_ownership, token_budget=1000)
    assert rejected.value.code == "integrity_violation"
    assert (
        full_context_from_snapshot(resolver, build, config, token_budget=1000)
        == accepted
    )


def test_frozen_parser_runtime_failure_remains_an_internal_fault(monkeypatch):
    resolver, build, config = _setup()
    accepted = full_context_from_snapshot(resolver, build, config, token_budget=1000)
    failure = RuntimeError("parser implementation failure")

    def broken_parse(*args, **kwargs):
        raise failure

    with monkeypatch.context() as patch:
        patch.setattr("datamodel_workflow.knowledge.loading.Graph.parse", broken_parse)
        with pytest.raises(RuntimeError) as rejected:
            full_context_from_snapshot(resolver, build, config, token_budget=1000)
        assert rejected.value is failure
    assert (
        full_context_from_snapshot(resolver, build, config, token_budget=1000)
        == accepted
    )
