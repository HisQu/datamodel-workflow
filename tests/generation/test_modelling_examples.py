"""Frozen task-qualified accepted examples in one modelling recipe."""

from __future__ import annotations

import json
import yaml
import pytest
from pydantic import ValidationError
from dataclasses import replace

from datamodel_workflow.generation.context import prepared_example_sources
from datamodel_workflow.generation.examples import (
    AcceptedExampleGroup,
    AcceptedExampleRevision,
    Example,
)
from datamodel_workflow.generation.modelling import (
    first_modelling_stage_messages,
    prepare_modelling,
)
from datamodel_workflow.core.errors import InvalidRequest
from tests.support.modelling import SOURCE, modelling_inputs, typed_modelling_recipe


def test_archived_flat_example_fields_are_not_accepted_for_new_inputs() -> None:
    values = modelling_inputs().model_dump(mode="json")
    with pytest.raises(ValidationError) as failure:
        type(modelling_inputs()).model_validate_json(
            json.dumps(
                {
                    **values,
                    "example_task": "annotation",
                    "examples": [],
                }
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("extra_forbidden", ("examples",)),
        ("extra_forbidden", ("example_task",)),
    }


def test_annotation_and_model_markers_freeze_one_group_contract_freeze_one_group_contract() -> (
    None
):
    base = modelling_inputs()
    primary = base.evidence.sources[0]
    example = Example(
        document=primary.document,
        source_text=primary.text,
        accepted_output={
            "explanation": "A petition links its petitioner to the record.",
            "tbox": "<urn:Petition> a <urn:Class> .",
            "abox": "<urn:alice> a <urn:Petition> .",
        },
        snapshot_sha256=base.scope.snapshot.closure_sha256,
        score=0.9,
        accepted=AcceptedExampleRevision(
            revision=1,
            thread_id="producer",
            attempt_id="attempt",
            draft_item_id="draft",
            draft_revision=1,
            operation_id="share",
        ),
    )
    with pytest.raises(ValidationError) as failure:
        AcceptedExampleGroup(
            task="datamodel",
            examples=(example,),
            requested_count=0,
            selection_reason="disabled_by_context_choice",
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\n{examples}\n{examples.datamodel:1}"
    )
    prompt_yaml = yaml.safe_dump(recipe, sort_keys=False)
    groups = (
        AcceptedExampleGroup(
            task="annotation",
            examples=(),
            requested_count=0,
            selection_reason="disabled_by_context_choice",
        ),
        AcceptedExampleGroup(
            task="datamodel",
            examples=(example,),
            requested_count=1,
            selection_reason="selected",
        ),
    )
    prepared = prepare_modelling(
        base.model_copy(
            update={"reuse": base.reuse.model_copy(update={"example_groups": groups})}
        ),
        prompt_yaml=prompt_yaml,
        source=SOURCE,
    )
    message_text = "\n".join(
        message.content or ""
        for _, messages in first_modelling_stage_messages(prepared)
        for message in messages
    )
    assert "(No annotation examples provided)" in message_text
    assert "A petition links its petitioner" in message_text
    assert "<urn:alice> a <urn:Petition>" in message_text
    assert "producer" not in message_text
    frozen = prepared.model_dump_json()
    assert '"example_groups"' in frozen
    assert '"evidence_documents"' not in frozen
    assert "example_task" not in frozen
    assert "evidence_documents" not in prepared_example_sources((example,))[
        0
    ].model_dump(
        mode="json",
    )
    related = replace(example, evidence_documents=(base.evidence.sources[1].document,))
    assert prepared_example_sources((related,))[0].evidence_documents == (
        base.evidence.sources[1].document,
    )
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            base.model_copy(
                update={
                    "reuse": base.reuse.model_copy(
                        update={
                            "example_groups": (
                                groups[0],
                                groups[1].model_copy(update={"requested_count": 0}),
                            )
                        }
                    )
                }
            ),
            prompt_yaml=prompt_yaml,
            source=SOURCE,
        )
    assert failure.value.code == ("modelling.example_count_mismatch")
