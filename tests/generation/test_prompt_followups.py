"""Versioned followups freeze correction roles/text and reject incomplete recipes."""

import json

import pytest
from pydantic import ValidationError
import yaml
from gta.completion import CompletionService, MockAdapter

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import Issue
from datamodel_workflow.generation.context import PreparedRun
from datamodel_workflow.generation.engine import prepare_annotation, run_annotation
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
    expanded_stage_messages,
    parse_prompt_set,
    render_followup_messages,
    validate_followup_messages,
)
from tests.support.annotation import SOURCE, VALID, annotation_inputs, response


def test_followup_static_blocks_and_shared_issue_data_are_bounded() -> None:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["schema_version"] = 2
    recipe["stages"] = [recipe["stages"][0]]
    recipe["blocks"] = {
        **recipe.get("blocks", {}),
        "correction": "Bitte korrigieren: {issues}",
        "done": "Bitte abschließen.",
    }
    stage = recipe["stages"][0]
    stage["feedback"] = [{"role": "developer", "template": "{block.correction}"}]
    stage["finish"] = [{"role": "user", "template": "{block.done}"}]
    parsed = parse_prompt_set(yaml.safe_dump(recipe))
    messages = expanded_stage_messages(parsed, stage["id"], kind="feedback")
    issues = (Issue(location="draft", code="invalid", message="Missing proof"),)
    assert render_followup_messages(messages, issues) == (
        ("developer", "Bitte korrigieren: draft: invalid: Missing proof"),
    )
    assert render_followup_messages(
        expanded_stage_messages(parsed, stage["id"], kind="finish")
    ) == (("user", "Bitte abschließen."),)
    for kind, template in (
        ("feedback", "{sources}"),
        ("finish", "{issues}"),
        ("feedback", "{issues:1}"),
        ("feedback", "No issues marker"),
    ):
        changed = json.loads(json.dumps(recipe))
        changed["stages"][0][kind] = [{"role": "user", "template": template}]
        with pytest.raises(ValidationError) as failure:
            parse_prompt_set(yaml.safe_dump(changed))
        assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
            ("value_error", ())
        }


def test_legacy_recipe_stays_readable_but_missing_configured_followups_fail_preparation() -> (
    None
):
    recipe = yaml.safe_load(bundled_annotation_prompt())
    recipe["stages"][0].pop("feedback")
    recipe["stages"][0].pop("finish")
    content = yaml.safe_dump(recipe)
    assert (
        "feedback" not in parse_prompt_set(content).model_dump(mode="json")["stages"][0]
    )
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(annotation_inputs(), prompt_yaml=content, source=SOURCE)
    assert failure.value.code == ("recipe.feedback_messages_required")
    prepare_annotation(
        annotation_inputs(feedback_limit=0), prompt_yaml=content, source=SOURCE
    )
    tool_recipe = yaml.safe_load(bundled_modelling_prompt())
    tool_recipe["stages"][0]["tools"] = ["term_lookup"]
    tool_recipe["stages"][0].pop("finish")
    with pytest.raises(InvalidRequest) as failure:
        validate_followup_messages(
            parse_prompt_set(yaml.safe_dump(tool_recipe)), feedback_limit=0
        )
    assert failure.value.code == ("recipe.finish_messages_required")


@pytest.mark.asyncio
async def test_personal_correction_role_text_and_finish_are_frozen_in_hash_and_transcript() -> (
    None
):
    recipe = yaml.safe_load(bundled_annotation_prompt())
    stage = recipe["stages"][0]
    stage["feedback"] = [
        {"role": "developer", "template": "Korrigieren Sie diese Fehler:\n{issues}"}
    ]
    stage["finish"] = [{"role": "user", "template": "Nur vorhandene Belege verwenden."}]
    content = yaml.safe_dump(recipe)
    prepared = prepare_annotation(
        annotation_inputs(), prompt_yaml=content, source=SOURCE
    )
    restored = PreparedRun.model_validate_json(prepared.model_dump_json())
    original = prepare_annotation(
        annotation_inputs(), prompt_yaml=bundled_annotation_prompt(), source=SOURCE
    )
    assert original.messages == restored.messages
    assert original.prompt_sha256 != restored.prompt_sha256
    assert restored.finish[0].content == "Nur vorhandene Belege verwenden."
    adapter = MockAdapter([response("invalid"), response(VALID)])
    result = await run_annotation(restored, service=CompletionService(adapter))
    correction = adapter.requests[1].messages[-1]
    assert correction.role == "developer"
    assert correction.content.startswith("Korrigieren Sie diese Fehler:\n")
    assert result.turns[1].messages[-1] == correction
    historical = json.loads(restored.model_dump_json())
    historical.pop("feedback")
    historical.pop("finish")
    legacy = PreparedRun.model_validate_json(json.dumps(historical))
    assert legacy.model_dump(mode="json") == historical
    unavailable = MockAdapter([response(VALID)])
    with pytest.raises(InvalidRequest) as failure:
        await run_annotation(legacy, service=CompletionService(unavailable))
    assert failure.value.code == ("recipe.feedback_messages_required")
    assert not unavailable.requests
