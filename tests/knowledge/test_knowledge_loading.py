"""Verified module bytes, source ownership and full-context runtime binding."""

from __future__ import annotations

import pytest

from tests.support.snapshots import cached_resolver

from datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from datamodel_workflow.datamodel_snapshots.models import (
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.knowledge.loading import full_context_from_snapshot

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
    with pytest.raises(ValueError):
        full_context_from_snapshot(resolver, build, config, token_budget=1)
    wrong = config.model_copy(
        update={
            "modules": (config.modules[0].model_copy(update={"path": "wrong.ttl"}),)
        }
    )
    assert wrong.modules[0].path != config.modules[0].path
    with pytest.raises(ValueError):
        full_context_from_snapshot(resolver, build, wrong, token_budget=1000)
    assert config.model_dump_json() == config_bytes
    assert full_context_from_snapshot(resolver, build, config, token_budget=1000) == accepted


def test_ranked_context_uses_research_terms_from_generic_corpus() -> None:
    resolver, build, config = _setup()
    context = full_context_from_snapshot(
        resolver, build, config, token_budget=1000,
        mode="ranked", query_text="Which Event does this report describe?",
    )
    assert context.mode == "ranked"
    assert "Event" in context.text
    assert context.terms[0].reason == "label match"
    with pytest.raises(ValueError):
        full_context_from_snapshot(
            resolver, build, config, token_budget=1000,
            mode="ranked", query_text="unrelated terminology",
        )
    assert full_context_from_snapshot(resolver, build, config, token_budget=1000, mode="ranked", query_text="Which Event does this report describe?") == context
