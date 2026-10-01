"""Non-RG deterministic mapping preserves exact fields and has draft authority only."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from dataclasses import replace

import pytest
from pydantic import ValidationError
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD

from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe, map_source
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.extraction.candidate import (
    prepare_candidate,
    prepare_mapping_candidate,
)
from datamodel_workflow.generation.applicability import RecipeApplicability
from datamodel_workflow.extraction.engine import check_extraction_proposal
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.generation.stages.modelling import validate_assertion_evidence
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from tests.support.extraction import PROMPT, SOURCE, extraction_contract, rdf_input


def _source(
    value=" Peter ",
    *,
    project="other-project",
    corpus="csv-corpus",
    revision="import:1",
):
    parsed = parse_import_bytes(
        f'id,name\nrecord-9,"{value}"\n'.encode(),
        ImportRecipe(
            version=1,
            format="csv",
            id_field="id",
            text_fields=("name",),
        ),
        ImportLimits(),
    )
    record = parsed.records[0]
    text = "\n".join(record.sections)
    document = document_reference(
        project_id=project,
        corpus_id=corpus,
        document_id=record.document_id,
        revision=revision,
        text=text,
    )
    return SourceDocument(
        source_id="record-9",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document, segment_id="name", text=text, start=0, end=len(text)
            ),
        ),
    )


def _recipe(**field_changes):
    field = {
        "segment_id": "name",
        "predicate_iri": str(RDFS.label),
        "transform": "trim",
        "rationale": "The reviewed name column names the person.",
    }
    field.update(field_changes)
    return MappingRecipe(
        recipe_id="csv-person",
        revision="1",
        subject_namespace="https://example.test/person/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="name",
        class_rationale="Each reviewed CSV row records one person.",
        fields=(MappingField(**field),),
    )


def _shaped_contract():
    contract = extraction_contract()
    shapes = rdf_input(
        "shapes.ttl",
        b"""
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<https://example.test/PersonShape> a sh:NodeShape ;
 sh:targetClass <https://example.test/Person> ;
 sh:property [ sh:path rdfs:label ; sh:minCount 1 ;
               sh:datatype <http://www.w3.org/2001/XMLSchema#string> ] .
""",
    )
    manifest = SnapshotManifest.model_validate_json(contract.manifest_json)
    modules = tuple(
        module.model_copy(
            update={
                "artifacts": tuple(
                    artifact.model_copy(
                        update={
                            "source": artifact.source.model_copy(
                                update={
                                    "sha256": shapes.sha256,
                                    "blob_sha": git_blob_sha(shapes.content),
                                }
                            )
                        }
                    )
                    if artifact.role == "shapes"
                    else artifact
                    for artifact in module.artifacts
                )
            }
        )
        for module in manifest.modules
    )
    manifest = manifest.model_copy(update={"modules": modules})
    return replace(
        contract,
        shapes=shapes,
        closure_sha256=manifest.closure_sha256,
        manifest_json=manifest.model_dump_json().encode(),
    )


def test_mapping_applicability_fences_direct_and_prepared_use_without_rebinding_recipe():
    source, original = _source(), _recipe()
    assert "applicability" not in original.model_dump(mode="json")
    assert (
        MappingRecipe.model_validate_json(original.model_dump_json()).sha256
        == original.sha256
    )
    condition = RecipeApplicability.model_validate(
        {
            "corpora": [
                {
                    "project_id": source.document.project_id,
                    "corpus_id": source.document.corpus_id,
                },
            ]
        }
    )
    scoped = original.model_copy(update={"applicability": condition})
    assert scoped.sha256 != original.sha256
    assert map_source(scoped, source).evidence == map_source(original, source).evidence
    candidate = prepare_mapping_candidate(extraction_contract(), scoped.sha256)
    prepared = prepare_extraction(
        candidate, source=source, intent="Map", selection=None, mapping_recipe=scoped
    )
    assert prepared.mapping_recipe == scoped
    assert prepared.mapping_recipe.sha256 == candidate.recipe_sha256
    foreign = _source(project="other", corpus=source.document.corpus_id)
    with pytest.raises(InvalidRequest) as failure:
        map_source(scoped, foreign)
    assert failure.value.code == "recipe.corpus_not_applicable"
    with pytest.raises(InvalidRequest) as failure:
        prepare_extraction(
            candidate,
            source=foreign,
            intent="Map",
            selection=None,
            mapping_recipe=scoped,
        )
    assert failure.value.code == "recipe.corpus_not_applicable"
    assert prepared.mapping_recipe.sha256 == candidate.recipe_sha256
    assert prepared.source.document == source.document


def test_imported_field_mapping_preserves_original_quote_and_deterministic_source_identity():
    source, recipe = _source(), _recipe()
    proposal = map_source(recipe, source)
    graph = Graph().parse(data=proposal.abox, format="nt")
    subject = next(graph.subjects(RDF.type, URIRef(recipe.class_iri)))
    assert graph.value(subject, RDFS.label) == Literal("Peter", datatype=XSD.string)
    assert proposal.evidence[1].quote == " Peter "
    assert proposal.evidence[1].basis == "interpretation"
    assert "trim" in proposal.evidence[1].rationale
    assert (
        validate_assertion_evidence(proposal.abox, proposal.evidence, (source,)).issues
        == ()
    )
    assert map_source(recipe, source) == proposal
    corrected = map_source(recipe, _source(" Petra ", revision="correction:2"))
    corrected_graph = Graph().parse(data=corrected.abox, format="nt")
    assert set(graph.subjects()) == set(corrected_graph.subjects())
    assert corrected.evidence[1].quote == " Petra "
    other = Graph().parse(
        data=map_source(recipe, _source(project="different-project")).abox, format="nt"
    )
    assert set(graph.subjects()).isdisjoint(other.subjects())
    assert recipe.sha256 != _recipe(transform="identity").sha256


@pytest.mark.parametrize(
    "datatype,value,expected",
    [
        ("integer", " +05 ", "5"),
        ("decimal", " 001.20 ", "1.20"),
        ("date", " 2026-09-30 ", "2026-09-30"),
        ("boolean", " 1 ", "true"),
    ],
)
def test_explicit_datatypes_keep_original_lexical_evidence(datatype, value, expected):
    source = _source(value)
    proposal = map_source(_recipe(datatype=datatype), source)
    assert proposal.evidence[1].object.value == expected
    assert proposal.evidence[1].quote == value
    assert (
        validate_assertion_evidence(proposal.abox, proposal.evidence, (source,)).issues
        == ()
    )


@pytest.mark.parametrize(
    "datatype,value",
    [
        ("integer", "5 kg"),
        ("decimal", "NaN"),
        ("date", "2026-02-30"),
        ("boolean", "yes"),
    ],
)
def test_invalid_types_and_units_are_not_guessed(datatype, value):
    with pytest.raises(InvalidRequest) as failure:
        map_source(_recipe(datatype=datatype), _source(value))
    assert failure.value.code == "corpus.mapping.literal_lexical"
    assert failure.value.issues[0]["type"] == "mapping_invalid_lexical"
    assert (
        map_source(_recipe(datatype="string"), _source(value)).evidence[1].object.value
        == value
    )


def test_authored_null_and_missing_field_rules_remain_explicit():
    with pytest.raises(InvalidRequest) as failure:
        map_source(_recipe(null_values=("unknown",)), _source("unknown"))
    assert failure.value.code == "corpus.mapping.field_required"
    assert failure.value.issues[0]["type"] == "mapping_missing_value"
    assert (
        len(
            map_source(
                _recipe(null_values=("unknown",), missing="omit"), _source("unknown")
            ).evidence
        )
        == 1
    )
    with pytest.raises(InvalidRequest) as missing:
        map_source(_recipe(segment_id="not-present"), _source())
    assert missing.value.code == "corpus.mapping.field_required"
    assert missing.value.issues[0]["type"] == "mapping_missing_value"
    assert (
        len(
            map_source(
                _recipe(segment_id="not-present", missing="omit"), _source()
            ).evidence
        )
        == 1
    )


def test_mapping_recipe_rejects_executable_and_unsupported_transform_or_datatype():
    for extra in (
        {"script": "arbitrary()"},
        {"transform": "guess_units"},
        {"datatype": "custom"},
    ):
        with pytest.raises(ValidationError) as failure:
            _recipe(**extra)
        assert failure.value.errors()[0]["type"] in {"extra_forbidden", "literal_error"}
    assert _recipe().fields[0].transform == "trim"


@pytest.mark.asyncio
async def test_mapping_uses_existing_extraction_checker_without_provider_execution():
    source = _source()
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    prepared = prepare_extraction(
        candidate,
        source=source,
        intent="Review this mapped record.",
        selection=CompletionSelection(provider="test", model="test"),
    )
    result = await check_extraction_proposal(
        prepared, map_source(_recipe(), source), bounded_executor=run_bounded
    )
    assert result.report.valid, result.report.issues
    assert result.checker_report is not None and not result.checker_report.blocking
    assert result.interpretation_present
    assert result.turns == result.transcript == result.usage_by_call == ()
    assert result.run_input_sha256 == prepared.input_sha256
    assert candidate.authority == "draft"
    invalid_recipe = _recipe().model_copy(
        update={"class_iri": "https://example.test/Unknown"}
    )
    rejected = await check_extraction_proposal(
        prepared, map_source(invalid_recipe, source), bounded_executor=run_bounded
    )
    assert not rejected.report.valid
    assert "unknown_class" in {issue.code for issue in rejected.report.issues}
    assert rejected.checker_report is None


@pytest.mark.asyncio
async def test_mapped_instance_shapes_fail_for_missing_or_incompatible_values_with_positive_control():
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=_shaped_contract()
    )
    for source, recipe in (
        (_source("unknown"), _recipe(null_values=("unknown",), missing="omit")),
        (_source("5"), _recipe(datatype="integer")),
        (_source(), _recipe()),
    ):
        prepared = prepare_extraction(
            candidate,
            source=source,
            intent="Review the mapped source.",
            selection=CompletionSelection(provider="test", model="test"),
        )
        result = await check_extraction_proposal(
            prepared, map_source(recipe, source), bounded_executor=run_bounded
        )
        expected_valid = (
            recipe.fields[0].datatype == "string"
            and recipe.fields[0].missing == "reject"
        )
        assert result.report.valid is expected_valid
        assert result.checker_report is not None
        assert result.checker_report.shacl.status == (
            "passed" if expected_valid else "failed"
        )
