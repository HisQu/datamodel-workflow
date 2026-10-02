"""Ontology template references retain exact module and blank-node evidence."""

import json
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import RDFS

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.generation.prompts import PromptMessage
from datamodel_workflow.knowledge.selection import OntologyPartReference
from datamodel_workflow.pipeline.context import render, verify_prepared
from datamodel_workflow.pipeline.models import RecordedRun
from datamodel_workflow.pipeline.recipes import bundled_recipe
from datamodel_workflow.rdf.graphs import RdfInput
from datamodel_workflow.runtime import pipeline_context
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE, ontology_context, prepared
from tests.support.knowledge import AXIOM_TBOX, EX


def ontology():
    context = ontology_context()
    manifest = SnapshotManifest.model_validate_json(context.base.manifest_json)
    module = manifest.modules[0]
    module = module.model_copy(
        update={
            "tbox": module.tbox.model_copy(
                update={
                    "sha256": utf8_sha256(AXIOM_TBOX),
                    "blob_sha": git_blob_sha(AXIOM_TBOX.encode()),
                }
            )
        }
    )
    manifest = manifest.model_copy(update={"modules": (module,)})
    base = replace(
        context.base,
        manifest_json=manifest.model_dump_json().encode(),
        closure_sha256=manifest.closure_sha256,
        modules=(RdfInput("core.ttl", AXIOM_TBOX.encode(), utf8_sha256(AXIOM_TBOX)),),
    )
    return context.model_copy(update={"base": base}), manifest


async def select(provider, rule):
    request = SimpleNamespace(step=SimpleNamespace(ontology_parts={"picked": rule}))
    return OntologyContext.model_validate_json(json.dumps(await provider(request)))


@pytest.mark.asyncio
async def test_module_and_term_union_is_explicit_and_index_built_once(monkeypatch):
    context, manifest = ontology()
    bounded = Mock(wraps=pipeline_context.run_bounded)
    monkeypatch.setattr(pipeline_context, "run_bounded", bounded)
    provider = pipeline_context._OntologyProvider(context, manifest)
    term = await select(provider, OntologyPartReference(iris=(str(EX.Petition),)))
    module = await select(provider, OntologyPartReference(modules=("core",)))
    union = await select(
        provider, OntologyPartReference(modules=("core",), iris=(str(EX.Petition),))
    )
    bounded.assert_called_once()
    term_graph = Graph().parse(data=term.parts["picked"].content, format="nt")
    module_graph = Graph().parse(data=module.parts["picked"].content, format="nt")
    assert (
        EX.Person,
        RDFS.comment,
        Literal("Unrelated neighboring named definition"),
    ) not in term_graph
    assert any(
        str(value) == "Reviewed axiom"
        for value in term_graph.objects(None, RDFS.comment)
    )
    assert any("minCardinality" in str(predicate) for _, predicate, _ in term_graph)
    assert len(module_graph) > len(term_graph)
    assert union.parts["picked"].content == module.parts["picked"].content
    assert term.parts["picked"].source_hashes == {"core.ttl": utf8_sha256(AXIOM_TBOX)}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "rule,code",
    [
        (OntologyPartReference(modules=("missing",)), "recipe.ontology_module_unknown"),
        (
            OntologyPartReference(iris=("https://example.test/missing",)),
            "knowledge.subset.unknown_term",
        ),
        (
            OntologyPartReference(modules=("core",), revision="f" * 64),
            "pipeline.ontology_part_revision",
        ),
    ],
)
async def test_unavailable_or_mismatched_ontology_references_reject(rule, code):
    context, manifest = ontology()
    with pytest.raises(InvalidRequest) as rejected:
        await select(pipeline_context._OntologyProvider(context, manifest), rule)
    assert rejected.value.code == code


@pytest.mark.asyncio
async def test_oversized_selection_rejects_without_truncating_axioms(monkeypatch):
    context, manifest = ontology()
    monkeypatch.setattr(pipeline_context, "MAX_PROMPT_BYTES", 1)
    with pytest.raises(InvalidRequest) as rejected:
        await select(
            pipeline_context._OntologyProvider(context, manifest),
            OntologyPartReference(iris=(str(EX.Petition),)),
        )
    assert rejected.value.code == "recipe.ontology_part_limit"


@pytest.mark.asyncio
async def test_selected_ontology_bytes_survive_preparation_and_history_roundtrip():
    context, manifest = ontology()
    selected = await select(
        pipeline_context._OntologyProvider(context, manifest),
        OntologyPartReference(iris=(str(EX.Petition),)),
    )
    recipe = bundled_recipe("annotation", SOURCE)
    first = recipe.steps[0].model_copy(
        update={
            "ontology_parts": {"picked": selected.parts["picked"].rule},
            "messages": (PromptMessage(role="user", template="{ontology.picked}"),),
        }
    )
    recipe = recipe.model_copy(update={"steps": (first, *recipe.steps[1:])})
    frozen = await prepared(
        REGISTRY, name="annotation", recipe=recipe, context=selected
    )
    recorded = RecordedRun.model_validate_json(
        RecordedRun(prepared=frozen, checkpoints=()).model_dump_json()
    )
    verify_prepared(recorded.prepared)
    part = recorded.prepared.steps[0].context["ontology"]["parts"]["picked"]
    assert (
        render(recorded.prepared.steps[0], {})[0].content
        == selected.parts["picked"].content
    )
    assert part["sha256"] == utf8_sha256(part["content"])
    assert part["closure_sha256"] == frozen.snapshot.closure_sha256
