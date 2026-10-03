"""Non-RG deterministic mapping preserves exact fields and has draft authority only."""

import pytest
from pydantic import ValidationError
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, XSD

from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
from datamodel_workflow.steps.mapping import map_source
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.corpus.applicability import RecipeApplicability
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.datamodel.design.proposals import validate_assertion_evidence
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)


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


def test_mapping_applicability_fences_use_without_rebinding_recipe():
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
    foreign = _source(project="other", corpus=source.document.corpus_id)
    with pytest.raises(InvalidRequest) as failure:
        map_source(scoped, foreign)
    assert failure.value.code == "recipe.corpus_not_applicable"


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
