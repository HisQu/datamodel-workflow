"""Shared prompt text resolves at exact authorized pins and freezes for execution."""

import json

import pytest
from pydantic import ValidationError
from requests import RequestException

from datamodel_workflow.datamodel_snapshots.errors import SnapshotSourceError

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.modelling_render import (
    first_modelling_stage_messages,
)
from datamodel_workflow.generation.prompts import (
    PromptSet,
    PromptSource,
    expanded_stage_messages,
    parse_prompt_set,
    resolve_prompt_blocks,
)
from tests.support.modelling import SOURCE, modelling_inputs

TEXT = "Exact shared policy for {intent}."
PIN = PromptSource(
    repository=SOURCE.repository,
    path="prompts/personal/alice/shared.yaml",
    commit_sha="b" * 40,
    scope="personal",
    owner_id="alice",
)


def donor() -> str:
    return json.dumps(
        {
            "schema_version": 2,
            "id": "shared",
            "blocks": {"policy": TEXT},
            "stages": [
                {
                    "id": "cqs",
                    "parser": "cq",
                    "validator": "cq",
                    "messages": [{"role": "user", "template": "{block.policy}"}],
                }
            ],
        }
    )


def recipe() -> PromptSet:
    return parse_prompt_set(
        json.dumps(
            {
                "schema_version": 2,
                "id": "caller",
                "block_sources": {
                    "shared_policy": {
                        "source": PIN.model_dump(mode="json"),
                        "block_id": "policy",
                        "sha256": utf8_sha256(TEXT),
                    }
                },
                "stages": [
                    {
                        "id": "cqs",
                        "parser": "cq",
                        "validator": "cq",
                        "feedback": [{"role": "user", "template": "Correct: {issues}"}],
                        "messages": [
                            {
                                "role": "user",
                                "template": "{block.shared_policy}\n{sources}\n{datamodel.relevant}\n{guidelines}\n{workflow_context}\n{proposal_schema}",
                            }
                        ],
                    }
                ],
            }
        )
    )


def test_exact_shared_block_resolution_preserves_origin_and_no_inline_fallback() -> (
    None
):
    reads = []

    def read(source):
        reads.append(source)
        return donor()

    original = recipe()
    with pytest.raises(InvalidRequest) as failure:
        expanded_stage_messages(original, "cqs")
    assert failure.value.code == ("prompt.blocks_resolution_required")
    resolved = resolve_prompt_blocks(original, SOURCE, reader=read)
    assert reads == [PIN]
    assert resolved.block_sources == {}
    assert resolved.blocks == {"shared_policy": TEXT}
    block = resolved.resolved_block_sources["shared_policy"]
    assert (
        block.source == PIN and block.text == TEXT and block.sha256 == utf8_sha256(TEXT)
    )
    assert (
        resolve_prompt_blocks(
            original,
            SOURCE,
            frozen=resolved.resolved_block_sources,
            reader=lambda _: pytest.fail("frozen replay read Git"),
        )
        == resolved
    )
    duplicate = original.model_dump(mode="json")
    duplicate["blocks"] = {"shared_policy": "Fallback"}
    with pytest.raises(ValidationError) as failure:
        PromptSet.model_validate(duplicate)
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


@pytest.mark.parametrize(
    "damage", ["repository", "hash", "missing", "private_scope", "owner_path", "nested"]
)
def test_invalid_or_unavailable_source_is_rejected_before_execution(damage) -> None:
    value = recipe().model_dump(mode="json")
    ref = value["block_sources"]["shared_policy"]
    donor_value = json.loads(donor())
    if damage == "repository":
        ref["source"]["repository"] = "Other/private"
    elif damage == "hash":
        ref["sha256"] = "f" * 64
    elif damage == "missing":
        ref["block_id"] = "absent"
    elif damage == "private_scope":
        ref["source"].update(scope="default", owner_id=None)
    elif damage == "owner_path":
        ref["source"]["owner_id"] = "mallory"
    else:
        donor_value["blocks"]["policy"] = "{block.policy}"
    with pytest.raises(InvalidRequest) as failure:
        resolve_prompt_blocks(
            PromptSet.model_validate(value),
            SOURCE,
            reader=lambda _: json.dumps(donor_value),
        )
    assert (
        failure.value.code
        == (
            {
                "repository": "prompt.block_repository_mismatch",
                "hash": "prompt.block_hash_mismatch",
                "missing": "prompt.block_missing",
                "private_scope": "prompt.block_personal_owner_required",
                "owner_path": "prompt.block_personal_path_mismatch",
                "nested": "prompt.block_revision_invalid",
            }[damage]
        )
    )


def test_prepared_graph_expands_shared_text_and_keeps_origin_without_execution_git_reads(
    monkeypatch,
) -> None:
    from datamodel_workflow.runtime import prompt_repository

    monkeypatch.setattr(
        prompt_repository,
        "read_pinned_prompt",
        lambda source: donor() if source == PIN else pytest.fail("unexpected source"),
    )
    prepared = prepare_modelling(
        modelling_inputs(),
        prompt_yaml=recipe().model_dump_json(),
        source=SOURCE,
        reader=prompt_repository.read_pinned_prompt,
    )
    graph = prepared.resolved_workflow.prompt_set
    assert graph.blocks == {} and graph.block_sources == {}
    assert graph.resolved_block_sources["shared_policy"].source == PIN
    assert graph.stages[0].messages[0].template.startswith(TEXT)
    monkeypatch.setattr(
        prompt_repository,
        "read_pinned_prompt",
        lambda _: pytest.fail("execution read Git"),
    )
    assert first_modelling_stage_messages(prepared)[0][1][0].content.startswith(
        "Exact shared policy for "
    )


def test_extraction_candidate_replays_frozen_block_without_git(monkeypatch) -> None:
    import yaml
    from dataclasses import replace
    from datamodel_workflow.extraction.candidate import (
        prepare_candidate,
        verify_candidate,
    )
    from datamodel_workflow.runtime import prompt_repository
    from datamodel_workflow.generation.prompts import prepare_prompt
    from tests.support.extraction import (
        PROMPT,
        SOURCE as EXTRACT_SOURCE,
        extraction_contract,
    )

    value = yaml.safe_load(PROMPT)
    extract_pin = PIN.model_copy(update={"repository": EXTRACT_SOURCE.repository})
    value["block_sources"] = {
        "policy": {
            "source": extract_pin.model_dump(mode="json"),
            "block_id": "policy",
            "sha256": utf8_sha256(TEXT),
        }
    }
    value["stages"][0]["messages"].append(
        {"role": "developer", "template": "{block.policy}"}
    )
    content = yaml.safe_dump(value)
    monkeypatch.setattr(prompt_repository, "read_pinned_prompt", lambda _: donor())
    frozen = prepare_prompt(
        content, EXTRACT_SOURCE, reader=prompt_repository.read_pinned_prompt
    )
    monkeypatch.setattr(
        prompt_repository,
        "read_pinned_prompt",
        lambda _: pytest.fail("bounded extraction read Git"),
    )
    candidate = prepare_candidate(
        prompt_source=EXTRACT_SOURCE,
        prompt_text=content,
        contract=extraction_contract(),
        frozen_prompt=frozen,
    )
    verify_candidate(candidate)
    assert candidate.prompt_set.resolved_block_sources["policy"].source == extract_pin
    changed = content.replace(utf8_sha256(TEXT), "f" * 64)
    frozen_state = (candidate.prompt_text, candidate.prompt_set.model_dump_json())
    with pytest.raises(IntegrityViolation) as failure:
        verify_candidate(replace(candidate, prompt_text=changed))
    assert failure.value.code == ("integrity_violation")
    assert (
        candidate.prompt_text,
        candidate.prompt_set.model_dump_json(),
    ) == frozen_state


def test_composed_starter_preserves_same_named_blocks_at_their_original_pins(
    monkeypatch,
) -> None:
    import yaml
    from datamodel_workflow.runtime import prompt_repository
    from datamodel_workflow.generation.prompts import (
        bundled_annotation_prompt,
        bundled_modelling_prompt,
    )
    from datamodel_workflow.generation.starters import build_starters
    from datamodel_workflow.generation.modelling_inputs import AnnotationSourceInput
    from datamodel_workflow.generation.context import SourceSection
    from datamodel_workflow.generation.examples import AcceptedExampleGroup

    model_pin = PIN
    annotation_pin = PIN.model_copy(update={"commit_sha": "c" * 40})
    text_by_pin = {
        model_pin.commit_sha: "Original modelling policy.",
        annotation_pin.commit_sha: "Original annotation policy.",
    }
    reads = []

    def read(source):
        reads.append(source)
        data = json.loads(donor())
        data["blocks"]["policy"] = text_by_pin[source.commit_sha]
        return json.dumps(data)

    monkeypatch.setattr(prompt_repository, "read_pinned_prompt", read)
    model = yaml.safe_load(bundled_modelling_prompt())
    annotation = yaml.safe_load(bundled_annotation_prompt())
    for value, pin in ((model, model_pin), (annotation, annotation_pin)):
        value["block_sources"] = {
            "policy": {
                "source": pin.model_dump(mode="json"),
                "block_id": "policy",
                "sha256": utf8_sha256(text_by_pin[pin.commit_sha]),
            }
        }
        value["stages"][0]["messages"].append(
            {"role": "developer", "template": "{block.policy}"}
        )
    composed = build_starters(
        SOURCE,
        yaml.safe_dump(model),
        (SOURCE, yaml.safe_dump(annotation)),
        reader=prompt_repository.read_pinned_prompt,
    )[0]
    assert reads == [model_pin, annotation_pin]
    assert composed.prompt_set.blocks == {}
    assert composed.prompt_set.block_sources["mod_policy"].source == model_pin
    assert composed.prompt_set.block_sources["ner_policy"].source == annotation_pin
    assert "{block.ner_policy}" in str(composed.prompt_set.stages[0].messages)
    assert "{block.mod_policy}" in str(composed.prompt_set.stages[1].messages)
    inputs = modelling_inputs()
    inputs = inputs.model_copy(
        update={
            "evidence": inputs.evidence.model_copy(
                update={
                    "annotation_sources": tuple(
                        AnnotationSourceInput(
                            source_id=source.source_id,
                            header=SourceSection(
                                text=source.text, start=0, end=len(source.text)
                            ),
                            allowed_labels=("Person",),
                        )
                        for source in inputs.evidence.sources
                    )
                }
            ),
            "reuse": inputs.reuse.model_copy(
                update={
                    "example_groups": tuple(
                        AcceptedExampleGroup(
                            task=task,
                            examples=(),
                            requested_count=1,
                            selection_reason="selected_examples_unavailable",
                        )
                        for task in ("annotation", "datamodel")
                    )
                }
            ),
        }
    )
    prepared = prepare_modelling(
        inputs,
        prompt_yaml=composed.prompt_set.model_dump_json(),
        source=SOURCE,
        reader=prompt_repository.read_pinned_prompt,
    )
    graph = prepared.resolved_workflow.prompt_set
    assert graph.resolved_block_sources["mod_policy"].source == model_pin
    assert graph.resolved_block_sources["ner_policy"].source == annotation_pin
    assert "Original annotation policy." in str(graph.stages[0].messages)
    assert "Original modelling policy." in str(graph.stages[1].messages)


def test_shared_blocks_require_an_explicit_reader_and_inline_recipes_do_not() -> None:
    with pytest.raises(InvalidRequest) as failure:
        resolve_prompt_blocks(recipe(), SOURCE)
    assert failure.value.code == "prompt.block_reader_required"
    inline = parse_prompt_set(donor())
    assert resolve_prompt_blocks(inline, PIN) is inline


@pytest.mark.parametrize(
    "error",
    [
        ValueError("reader transport failure"),
        UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid donor encoding"),
        KeyError("reader cache failure"),
        OSError("reader I/O failure"),
        RequestException("donor network failure"),
        SnapshotSourceError(
            "invalid donor transport", code="snapshot.source.pinned_bytes_mismatch"
        ),
        IntegrityViolation("invalid stored donor"),
    ],
)
def test_donor_reader_failures_keep_their_own_error_contract(error) -> None:
    def read(_source):
        raise error

    with pytest.raises(type(error)) as failure:
        resolve_prompt_blocks(recipe(), SOURCE, reader=read)
    assert failure.value is error


@pytest.mark.parametrize(
    "content",
    ["[", "[]", "x" * (128 * 1024 + 1), "{}"],
    ids=["yaml", "mapping", "size", "schema"],
)
def test_invalid_donor_syntax_has_a_deliberate_block_rule(content) -> None:
    with pytest.raises(InvalidRequest) as failure:
        resolve_prompt_blocks(recipe(), SOURCE, reader=lambda _: content)
    assert failure.value.code == "prompt.block_revision_invalid"


@pytest.mark.parametrize(
    "damage", [{"block_id": "other"}, {"text": "corrupt frozen text"}]
)
def test_frozen_block_corruption_remains_an_integrity_failure(damage) -> None:
    original = recipe()
    resolved = resolve_prompt_blocks(original, SOURCE, reader=lambda _: donor())
    frozen = dict(resolved.resolved_block_sources)
    frozen["shared_policy"] = frozen["shared_policy"].model_copy(update=damage)
    with pytest.raises(IntegrityViolation) as failure:
        resolve_prompt_blocks(original, SOURCE, frozen=frozen)
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_personal_save_resolves_with_its_injected_reader_before_writing() -> None:
    from datamodel_workflow.generation.prompts import save_personal_prompt

    personal = PIN.model_copy(update={"path": "prompts/personal/alice/caller.yaml"})
    original = recipe()
    calls = []

    def read(source):
        calls.append(("read", source))
        return donor()

    async def write(source, content):
        calls.append(("write", source, content))

    result = await save_personal_prompt(
        actor_id="alice",
        source=personal,
        content=original.model_dump_json(),
        reader=read,
        writer=write,
    )
    assert result == original
    assert calls == [("read", PIN), ("write", personal, original.model_dump_json())]
