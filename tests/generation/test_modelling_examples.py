"""Frozen task-qualified accepted examples in one modelling recipe."""

from __future__ import annotations

import yaml
import pytest
from dataclasses import replace

from src.datamodel_workflow.generation.context import prepared_example_sources
from src.datamodel_workflow.generation.examples import (
    AcceptedExampleGroup, AcceptedExampleRevision, Example,
)
from src.datamodel_workflow.generation.modelling import (
    first_modelling_stage_messages, prepare_modelling,
)
from src.datamodel_workflow.generation.modelling_inputs import effective_example_groups
from tests.support.modelling import SOURCE, modelling_inputs, typed_modelling_recipe


def test_empty_legacy_annotation_selection_keeps_one_tool_group_without_changing_json() -> None:
    legacy = modelling_inputs(
        example_task="annotation", example_selection_reason="disabled_by_context_choice",
    )
    groups = effective_example_groups(legacy)
    assert len(groups) == 1
    assert groups[0].task == "annotation"
    assert groups[0].examples == ()
    assert groups[0].selection_reason == "disabled_by_context_choice"
    assert '"example_groups"' not in legacy.model_dump_json()


def test_mixed_legacy_annotation_and_typed_model_marker_freeze_one_group_contract() -> None:
    base = modelling_inputs()
    primary = base.sources[0]
    example = Example(
        document=primary.document, source_text=primary.text,
        accepted_output={
            "explanation": "A petition links its petitioner to the record.",
            "tbox": "<urn:Petition> a <urn:Class> .",
            "abox": "<urn:alice> a <urn:Petition> .",
        },
        snapshot_sha256=base.snapshot.closure_sha256, score=0.9,
        accepted=AcceptedExampleRevision(
            revision=1, thread_id="producer", attempt_id="attempt",
            draft_item_id="draft", draft_revision=1, operation_id="share",
        ),
    )
    with pytest.raises(ValueError, match="requested task count"):
        AcceptedExampleGroup(
            task="datamodel", examples=(example,), requested_count=0,
            selection_reason="disabled_by_context_choice",
        )
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\n{examples}\n{examples.datamodel:1}"
    )
    prompt_yaml = yaml.safe_dump(recipe, sort_keys=False)
    groups = (
        AcceptedExampleGroup(
            task="annotation", examples=(), requested_count=0,
            selection_reason="disabled_by_context_choice",
        ),
        AcceptedExampleGroup(
            task="datamodel", examples=(example,), requested_count=1,
            selection_reason="selected",
        ),
    )
    prepared = prepare_modelling(
        base.model_copy(update={"example_groups": groups}),
        prompt_yaml=prompt_yaml, source=SOURCE,
    )
    message_text = "\n".join(
        message.content or "" for _, messages in first_modelling_stage_messages(prepared)
        for message in messages
    )
    assert "(No annotation examples provided)" in message_text
    assert "A petition links its petitioner" in message_text
    assert "<urn:alice> a <urn:Petition>" in message_text
    assert "producer" not in message_text
    frozen = prepared.model_dump_json()
    assert '"example_groups"' in frozen
    assert '"evidence_documents"' not in frozen
    assert '"examples":[]' in frozen  # Legacy field remains empty for old JSON shape.
    assert "evidence_documents" not in prepared_example_sources((example,))[0].model_dump(
        mode="json",
    )
    related = replace(example, evidence_documents=(base.sources[1].document,))
    assert prepared_example_sources((related,))[0].evidence_documents == (
        base.sources[1].document,
    )
    with pytest.raises(ValueError, match="count differs"):
        prepare_modelling(
            base.model_copy(update={"example_groups": (
                groups[0], groups[1].model_copy(update={"requested_count": 0}),
            )}), prompt_yaml=prompt_yaml, source=SOURCE,
        )
