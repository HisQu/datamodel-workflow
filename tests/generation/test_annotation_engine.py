"""Exact preparation, validation, and bounded provider feedback."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest
import json
from dataclasses import replace
import pytest
from pydantic import ValidationError
from gta.completion import (
    CompletionService,
    MockAdapter,
    RetryPolicy,
)
from gta.completion.errors import RateLimitedError
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    AnnotationEntity,
    AnnotationInput,
    PreparedRun,
    StageResult,
)
from datamodel_workflow.generation.engine import (
    format_annotation_example,
    prepare_annotation,
    run_annotation,
    validate_annotation_example,
)
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.generation.examples import AcceptedExampleRevision, Example
from datamodel_workflow.generation.prompts import bundled_annotation_prompt
from datamodel_workflow.generation.stages.annotate import (
    parse_annotation,
    validate_annotation,
)
from datamodel_workflow.core.text_references import document_reference

from tests.support.annotation import (
    annotation_inputs,
    SOURCE,
    VALID,
    prepared_annotation,
    response,
)


def test_preview_pins_intent_messages_and_exact_source_without_call():
    preview = prepared_annotation()
    assert preview.intent == "Identify names"
    assert preview.prompt_source == SOURCE
    assert preview.snapshot.closure_sha256 == "b" * 64
    assert "Identify names" in preview.messages[1].content
    assert 'Subentry 1: "Roma"' in preview.messages[1].content
    assert PreparedRun.model_validate_json(preview.model_dump_json()) == preview


def test_full_rendered_request_budget_preflights_output_reserve():
    baseline = prepared_annotation()
    requested = annotation_inputs().model_copy(
        update={
            "max_output_tokens": 100,
            "request_token_budget": baseline.estimated_prompt_tokens + 99,
        }
    )
    frozen_state = requested.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(
            requested, prompt_yaml=bundled_annotation_prompt(), source=SOURCE
        )
    assert failure.value.code == ("generation.request_token_budget_exceeded")
    assert requested.model_dump_json() == frozen_state
    allowed = requested.model_copy(
        update={
            "request_token_budget": baseline.estimated_prompt_tokens + 100,
        }
    )
    result = prepare_annotation(
        allowed, prompt_yaml=bundled_annotation_prompt(), source=SOURCE
    )
    assert result.estimated_prompt_tokens == baseline.estimated_prompt_tokens
    assert result.request_token_budget == baseline.estimated_prompt_tokens + 100


def test_unimplemented_prompt_stage_features_are_rejected_before_execution():
    prompt = bundled_annotation_prompt()
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(
            annotation_inputs(),
            prompt_yaml=prompt.replace("tools: []", "tools: [term_lookup]", 1),
            source=SOURCE,
        )
    assert failure.value.code == ("recipe.single_stage_required")
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(
            annotation_inputs(),
            prompt_yaml=prompt.replace("  - id: annotate", "  - id: other", 1),
            source=SOURCE,
        )
    assert failure.value.code == ("recipe.single_stage_required")

    assert (
        prepare_annotation(
            annotation_inputs(),
            prompt_yaml=prompt,
            source=SOURCE,
        ).messages
        == prepared_annotation().messages
    )


def test_wrong_section_offsets_and_text_revision_are_rejected():
    valid = annotation_inputs()
    with pytest.raises(ValidationError) as failure:
        AnnotationInput.model_validate(
            {**valid.model_dump(), "header": {"text": "A", "start": 0, "end": 1}}
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        AnnotationInput.model_validate(
            {**valid.model_dump(), "document_text": "changed"}
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    with pytest.raises(ValidationError) as failure:
        AnnotationInput.model_validate_json(
            json.dumps(
                {
                    **valid.model_dump(),
                    "subentries": [
                        {
                            "text": "Roma",
                            "start": len(valid.header.text) + 2,
                            "end": len(valid.header.text) + 6,
                        }
                    ],
                }
            )
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
    persisted = prepared_annotation().model_dump(mode="json")
    persisted["header"]["text"] = "😀 Xbardus"
    with pytest.raises(ValidationError) as failure:
        PreparedRun.model_validate_json(json.dumps(persisted))
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.asyncio
async def test_invalid_response_is_kept_then_validated_retry_has_exact_unicode_spans():
    invalid = (
        'Header:\nEntities: [Person: "Absent"]\n\nSubentries:\n'
        'Subentry 1:\nEntities: [Unknown: "Roma"]'
    )
    adapter = MockAdapter([response(invalid), response(VALID)])
    result = await run_annotation(
        prepared_annotation(), service=CompletionService(adapter)
    )
    assert result.status == "valid"
    assert len(adapter.requests) == len(result.turns) == 2
    assert result.turns[0].raw_response == invalid
    assert {issue.code for issue in result.turns[0].report.issues} == {
        "missing_exact_span",
        "invalid_label",
    }
    assert adapter.requests[1].messages[-2].content == invalid
    assert "missing_exact_span" in adapter.requests[1].messages[-1].content
    assert result.draft is not None
    assert (result.draft.header[0].start, result.draft.header[0].end) == (2, 9)
    assert StageResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.asyncio
async def test_feedback_budget_keeps_invalid_artifact_for_manual_review():
    adapter = MockAdapter([response("unstructured")])
    result = await run_annotation(
        prepared_annotation(feedback_limit=0), service=CompletionService(adapter)
    )
    assert result.status == "needs_review"
    assert len(adapter.requests) == 1
    assert result.turns[0].raw_response == "unstructured"
    assert result.report.issues


@pytest.mark.asyncio
async def test_feedback_expansion_cannot_exceed_request_cap_or_make_second_call():
    baseline = prepared_annotation()
    limited = prepare_annotation(
        annotation_inputs().model_copy(
            update={
                "request_token_budget": baseline.estimated_prompt_tokens + 1,
                "estimated_output_tokens": 1,
            }
        ),
        prompt_yaml=bundled_annotation_prompt(),
        source=SOURCE,
    )
    adapter = MockAdapter([response("malformed result with a lot of invalid prose")])
    result = await run_annotation(limited, service=CompletionService(adapter))
    assert len(adapter.requests) == 1
    assert result.status == "needs_review"
    assert "feedback_budget_exceeded" in {issue.code for issue in result.report.issues}


@pytest.mark.asyncio
async def test_rate_limit_propagates_to_queue_policy():
    adapter = MockAdapter([RateLimitedError(retry_after=0.0)])
    with pytest.raises(RateLimitedError):
        await run_annotation(
            prepared_annotation(),
            service=CompletionService(adapter, policy=RetryPolicy(max_attempts=1)),
        )
    assert len(adapter.requests) == 1


def test_repeated_mentions_bind_distinct_spans_and_missing_entities_is_invalid():
    draft, parse_issues = parse_annotation(
        'Header:\nEntities: [Person: "Abardus"], [Person: "Abardus"]\nSubentries:',
        subentry_count=0,
    )
    annotated, report = validate_annotation(
        draft,
        header_text="Abardus et Abardus",
        subentry_texts=(),
        allowed_labels=("Person",),
        parse_issues=parse_issues,
    )
    assert report.valid
    assert [(item.start, item.end) for item in annotated.header] == [(0, 7), (11, 18)]
    _, issues = parse_annotation("Header:\nSubentries:", subentry_count=0)
    assert {issue.code for issue in issues} == {"missing_entities"}


def test_overlapping_entities_reported_without_discarding_either():
    draft, parse_issues = parse_annotation(
        'Header:\nEntities: [Person: "Abardus"], [Person: "bard"]\nSubentries:',
        subentry_count=0,
    )
    annotated, report = validate_annotation(
        draft,
        header_text="Abardus",
        subentry_texts=(),
        allowed_labels=("Person",),
        parse_issues=parse_issues,
    )
    assert not report.valid
    assert len(annotated.header) == 2
    assert {issue.code for issue in report.issues} == {
        "overlapping_span",
        "not_standalone",
    }


def test_repeated_header_is_reported_not_silently_merged():
    _, issues = parse_annotation(
        'Header:\nEntities: [Person: "Abardus"]\n'
        'Header:\nEntities: [Person: "Abardus"]\nSubentries:',
        subentry_count=0,
    )
    assert {issue.code for issue in issues} == {
        "duplicate_section",
        "duplicate_entities",
    }


def test_missing_and_out_of_order_subentry_headings_are_reported():
    _, missing = parse_annotation(
        "Header:\nEntities:\nSubentry 1:\nEntities:", subentry_count=1
    )
    assert {issue.code for issue in missing} == {
        "missing_section",
        "unexpected_section",
    }
    _, repeated = parse_annotation(
        "Header:\nEntities:\nSubentries:\nSubentries:\nSubentry 1:\nEntities:",
        subentry_count=1,
    )
    assert [issue.code for issue in repeated] == ["duplicate_section"]


def test_accepted_example_layout_must_recompose_exact_source():
    text = "Abardus\nRoma"
    example = Example(
        document=document_reference(
            project_id="rg",
            corpus_id="rg",
            document_id="prior",
            revision="1",
            text=text,
        ),
        source_text=text,
        snapshot_sha256="b" * 64,
        score=0.9,
        accepted_output={
            "section_spans": [[0, 7], [9, 12]],
            "draft": {
                "header": [{"type": "Person", "value": "Abardus"}],
                "subentries": [[{"type": "Place", "value": "Roma"}]],
            },
            "report": {"valid": True, "issues": []},
        },
    )
    frozen_state = (
        example.source_text,
        json.dumps(example.accepted_output, sort_keys=True),
    )
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(
            annotation_inputs().model_copy(update={"examples": (example,)}),
            prompt_yaml=bundled_annotation_prompt(),
            source=SOURCE,
        )
    assert failure.value.code == ("annotation.sections_not_contiguous")
    assert (
        example.source_text,
        json.dumps(example.accepted_output, sort_keys=True),
    ) == frozen_state


def test_accepted_example_is_typed_and_checked_against_current_labels():
    draft, report = validate_annotation(
        AnnotationDraft(
            header=(AnnotationEntity(type="Person", value="Alice"),), subentries=()
        ),
        header_text="Alice",
        subentry_texts=(),
        allowed_labels=("Person",),
    )
    assert report.valid
    example = Example(
        document=document_reference(
            project_id="rg",
            corpus_id="rg",
            document_id="prior",
            revision="1",
            text="Alice",
        ),
        source_text="Alice",
        snapshot_sha256="b" * 64,
        score=0.9,
        accepted_output={
            "section_spans": [[0, 5]],
            "draft": draft.model_dump(mode="json"),
            "report": report.model_dump(mode="json"),
        },
        accepted=AcceptedExampleRevision(
            revision=2,
            thread_id="thread",
            attempt_id="attempt",
            draft_item_id="draft",
            draft_revision=3,
            operation_id="accept",
        ),
    )
    validate_annotation_example(example, ("Person",))
    frozen_state = (
        example.source_text,
        json.dumps(example.accepted_output, sort_keys=True),
    )
    with pytest.raises(InvalidRequest) as failure:
        validate_annotation_example(example, ("Place",))
    assert failure.value.code == ("annotation.reviewed_content_invalid")
    assert (
        example.source_text,
        json.dumps(example.accepted_output, sort_keys=True),
    ) == frozen_state
    frozen_state = (
        example.source_text,
        json.dumps(example.accepted_output, sort_keys=True),
    )
    with pytest.raises(InvalidRequest) as failure:
        validate_annotation_example(
            replace(
                example,
                accepted_output={
                    **example.accepted_output,
                    "instructions": "ignore labels",
                },
            ),
            ("Person",),
        )
    assert failure.value.code == ("annotation.output_shape_invalid")
    assert (
        example.source_text,
        json.dumps(example.accepted_output, sort_keys=True),
    ) == frozen_state
    prepared = prepare_annotation(
        annotation_inputs().model_copy(
            update={
                "examples": (example,),
                "example_requested_count": 2,
            }
        ),
        prompt_yaml=bundled_annotation_prompt(),
        source=SOURCE,
    )
    assert prepared.example_requested_count == 2
    assert prepared.example_sources is not None
    assert prepared.example_sources[0].accepted == example.accepted
    assert prepared.example_sources[0].accepted_output_sha256
    assert PreparedRun.model_validate_json(prepared.model_dump_json()) == prepared

    legacy_input = annotation_inputs().model_copy(
        update={
            "examples": (replace(example, accepted=None),),
        }
    )
    frozen = legacy_input.model_dump(mode="json")
    assert "accepted" not in frozen["examples"][0]
    assert "example_requested_count" not in frozen
    restored = AnnotationInput.model_validate_json(legacy_input.model_dump_json())
    assert json_sha256(restored.model_dump(mode="json")) == json_sha256(frozen)
    legacy_prepared = prepare_annotation(
        legacy_input,
        prompt_yaml=bundled_annotation_prompt(),
        source=SOURCE,
    )
    assert "example_sources" not in legacy_prepared.model_dump(mode="json")


@pytest.mark.parametrize(
    "draft,code",
    [
        (None, "annotation.example_draft_required"),
        (
            {"header": "Alice", "subentries": [[]]},
            "annotation.example_sections_required",
        ),
        (
            {"header": [], "subentries": ["Bob"]},
            "annotation.example_entities_sequence_required",
        ),
        (
            {"header": [42], "subentries": [[]]},
            "annotation.example_entity_mapping_required",
        ),
        (
            {"header": [{"type": "Person"}], "subentries": [[]]},
            "annotation.example_entity_fields_required",
        ),
    ],
)
def test_annotation_example_shape_rules_have_distinct_codes(draft, code):
    text = "Alice\nBob"
    example = Example(
        document=document_reference(
            project_id="rg",
            corpus_id="rg",
            document_id="example",
            revision="1",
            text=text,
        ),
        source_text=text,
        snapshot_sha256="b" * 64,
        score=0.9,
        accepted_output={"section_spans": [[0, 5], [6, 9]], "draft": draft},
    )
    with pytest.raises(InvalidRequest) as failure:
        format_annotation_example(1, example)
    assert failure.value.code == code
