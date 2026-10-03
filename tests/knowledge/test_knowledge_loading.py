"""Verified module bytes, source ownership and full-context runtime binding."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256

import pytest


from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.datamodel.snapshots.models import (
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.knowledge.loading import (
    knowledge_from_frozen_inputs,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.rdf.graphs import RdfInput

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
    return (
        build.manifest,
        (RdfInput(pinned.path, pinned.content, build.manifest.modules[0].tbox.sha256),),
        config,
    )


def _token_count(text):
    return len(text.split())


def _context(manifest, sources, config, **options):
    options.setdefault("token_counter", _token_count)
    return knowledge_from_frozen_inputs(manifest, sources, config, **options).context


def test_uses_verified_source_bytes_and_all_own_terms() -> None:
    manifest, sources, config = _setup()
    context = _context(manifest, sources, config, token_budget=1000)
    assert "Event" in context.text
    assert {term.term.iri for term in context.terms} == {IRI + "Event"}
    assert context.mode == "full"
    assert context.identity_sha256 != manifest.closure_sha256


def test_fails_on_missing_ownership_or_unapproved_truncation() -> None:
    manifest, sources, config = _setup()
    accepted = _context(manifest, sources, config, token_budget=1000)
    config_bytes = config.model_dump_json()
    with pytest.raises(InvalidRequest) as rejected:
        _context(manifest, sources, config, token_budget=1)
    assert rejected.value.code == "knowledge.context.full_budget_exceeded"
    wrong = config.model_copy(
        update={
            "modules": (config.modules[0].model_copy(update={"path": "wrong.ttl"}),)
        }
    )
    assert wrong.modules[0].path != config.modules[0].path
    with pytest.raises(IntegrityViolation) as rejected:
        _context(manifest, sources, wrong, token_budget=1000)
    assert rejected.value.code == "integrity_violation"
    assert config.model_dump_json() == config_bytes
    assert _context(manifest, sources, config, token_budget=1000) == accepted


def test_ranked_context_uses_research_terms_from_generic_corpus() -> None:
    manifest, sources, config = _setup()
    context = _context(
        manifest,
        sources,
        config,
        token_budget=1000,
        mode="ranked",
        query_text="Which Event does this report describe?",
    )
    assert context.mode == "ranked"
    assert "Event" in context.text
    assert context.terms[0].reason == "label match"
    with pytest.raises(InvalidRequest) as rejected:
        _context(
            manifest,
            sources,
            config,
            token_budget=1000,
            mode="ranked",
            query_text="unrelated terminology",
        )
    assert rejected.value.code == "knowledge.context.empty"
    assert (
        _context(
            manifest,
            sources,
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
    manifest, sources, config = _setup()
    module = manifest.modules[0]
    source = RdfInput(module.tbox.path, sources[0].content, module.tbox.sha256)
    accepted = knowledge_from_frozen_inputs(
        manifest,
        (source,),
        config,
        token_budget=1000,
        token_counter=_token_count,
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
            damaged_manifest,
            sources,
            config,
            token_budget=1000,
            token_counter=_token_count,
        )
    assert rejected.value.code == "integrity_violation"
    assert (
        knowledge_from_frozen_inputs(
            manifest,
            (source,),
            config,
            token_budget=1000,
            token_counter=_token_count,
        )
        == accepted
    )


def test_full_context_with_no_owned_terms_is_an_integrity_failure():
    manifest, sources, config = _setup()
    accepted = _context(manifest, sources, config, token_budget=1000)
    empty_ownership = config.model_copy(update={"modules": ()})
    with pytest.raises(IntegrityViolation) as rejected:
        _context(manifest, sources, empty_ownership, token_budget=1000)
    assert rejected.value.code == "integrity_violation"
    assert _context(manifest, sources, config, token_budget=1000) == accepted


def test_frozen_parser_runtime_failure_remains_an_internal_fault(monkeypatch):
    manifest, sources, config = _setup()
    accepted = _context(manifest, sources, config, token_budget=1000)
    failure = RuntimeError("parser implementation failure")

    def broken_parse(*args, **kwargs):
        raise failure

    with monkeypatch.context() as patch:
        patch.setattr("datamodel_workflow.knowledge.loading.Graph.parse", broken_parse)
        with pytest.raises(RuntimeError) as rejected:
            _context(manifest, sources, config, token_budget=1000)
        assert rejected.value is failure
    assert _context(manifest, sources, config, token_budget=1000) == accepted
