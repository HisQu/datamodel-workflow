"""Exact prompt materials stay citation evidence rather than extraction targets."""

from __future__ import annotations

from tests.support.modelling import modelling_evidence

import json

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.modelling_inputs import evidence_sources
from datamodel_workflow.generation.modelling_render import (
    _values,
    material_source,
    render_modelling_stage_messages,
)
from datamodel_workflow.generation.prompts import PromptSet, PromptSource
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from tests.support.modelling import modelling_inputs


def _source() -> PromptSource:
    return PromptSource(
        repository="HisQu/Prompts",
        commit_sha="a" * 40,
        path="prompts/default.yaml",
        scope="default",
    )


def _recipe(reference) -> PromptSet:
    return PromptSet.model_validate(
        {
            "schema_version": 2,
            "id": "pinned_material",
            "materials": {"archive": reference.model_dump(mode="json")},
            "stages": [
                {
                    "id": "cq",
                    "parser": "cq",
                    "validator": "cq",
                    "messages": [
                        {
                            "role": "user",
                            "template": (
                                "Intent: {intent}\nCurrent: {sources}\nReference: {material.archive}\n"
                                "Guidelines: {guidelines}\nModel: {datamodel.relevant}\n"
                                "Policy: {workflow_context}\nReturn: {proposal_schema}"
                            ),
                        }
                    ],
                }
            ],
        }
    )


def _archive() -> SourceDocument:
    text = "Older source statement."
    document = document_reference(
        project_id="rg",
        corpus_id="corpus",
        document_id="archive",
        revision="old-7",
        text=text,
    )
    return SourceDocument(
        source_id="archive",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document,
                segment_id="all",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )


def test_historical_material_renders_exact_revision_without_becoming_primary():
    archive = _archive()
    inputs = modelling_inputs(
        evidence=modelling_evidence(reference_materials=(archive,))
    )
    recipe = _recipe(archive.document)
    prepared = prepare_modelling(
        inputs, prompt_yaml=recipe.model_dump_json(), source=_source()
    )
    assert prepared.inputs.evidence.sources == inputs.evidence.sources
    assert evidence_sources(prepared.inputs) == (*inputs.evidence.sources, archive)
    assert material_source(prepared.inputs, recipe, "archive") == archive

    message = render_modelling_stage_messages(
        recipe,
        recipe.stages[0],
        prepared.inputs,
        _values(prepared.inputs),
    )[0].content
    current, remainder = message.split("\nReference: ")
    reference = remainder.split("\nGuidelines: ")[0]
    assert "archive" not in current
    assert json.loads(reference)["document"] == archive.document.model_dump(mode="json")


def test_material_requires_exact_frozen_revision_and_old_defaults_stay_omitted():
    archive = _archive()
    recipe = _recipe(archive.document)
    with pytest.raises(InvalidRequest) as error:
        prepare_modelling(
            modelling_inputs(), prompt_yaml=recipe.model_dump_json(), source=_source()
        )
    assert error.value.code == ("modelling.material_revision_required")
    assert "reference_materials" not in modelling_inputs().model_dump(mode="json")
    assert "example_requested_count" not in modelling_inputs().model_dump(mode="json")
    assert "example_selection_warnings" not in modelling_inputs().model_dump(
        mode="json"
    )
