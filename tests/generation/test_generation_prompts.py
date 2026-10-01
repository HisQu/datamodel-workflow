"""Prompt templates are versioned data with bounded, explicit substitutions."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
import json
from pathlib import Path

from datamodel_workflow.generation.prompts import (
    save_personal_prompt,
    PromptSet,
    PromptSource,
    bundled_annotation_prompt,
    example_markers,
    expanded_stage_messages,
    parse_prompt_set,
    placeholders,
    render_messages,
    stage_placeholders,
    personal_prompt_path,
)
from datamodel_workflow.runtime.prompt_repository import (
    read_pinned_prompt,
    write_personal_branch,
)
from datamodel_workflow.datamodel_snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.core.errors import IntegrityViolation


def source(scope="personal", owner="one") -> PromptSource:
    return PromptSource(
        repository="HisQu/Prompts",
        commit_sha="a" * 40,
        path=(
            personal_prompt_path(owner, "rg_annotation_v1")
            if owner
            else "prompts/default.yaml"
        ),
        scope=scope,
        owner_id=owner,
    )


def test_bundled_v2_prompt_is_safe_versioned_and_renders_intent():
    parsed = parse_prompt_set(bundled_annotation_prompt())
    assert parsed.schema_version == 2
    assert parsed.stages[0].id == "annotate"
    rendered = render_messages(
        parsed,
        "annotate",
        {
            "intent": "Find the named people",
            "allowed_labels": "Person",
            "category_names": "Names",
            "guidelines": "#### Label: Person",
            "document.header": "Abardus",
            "document.subentries": "(No subentries)",
            "datamodel.relevant": "",
        },
    )
    assert "Find the named people" in rendered[1][1]
    assert 'Header:\n"Abardus"' in rendered[1][1]
    assert "(No annotation examples provided)" in rendered[1][1]


def test_bundled_v2_annotation_prompt_preserves_frozen_instructions():
    baseline = json.loads(
        (Path(__file__).parent.parent / "fixtures/ner_prompt_baseline.json").read_text(
            encoding="utf-8"
        )
    )
    guidelines = baseline["guidelines"]
    parsed = parse_prompt_set(bundled_annotation_prompt())
    new_system, new_user = (
        content
        for _, content in render_messages(
            parsed,
            "annotate",
            {
                "intent": "Find people",
                "allowed_labels": "Person",
                "category_names": "Names",
                "guidelines": guidelines,
                "document.header": "Abardus",
                "document.subentries": "(No subentries)",
                "datamodel.relevant": "",
            },
        )
    )
    # The port removes trailing spaces and adds the explicit initial user intent.
    assert new_system == "\n".join(
        line.rstrip() for line in baseline["system"].splitlines()
    )
    assert new_user.replace(
        "--- USER REQUEST ---\nFind people\n--- END USER REQUEST ---\n\n", ""
    ) == "\n".join(line.rstrip() for line in baseline["user"].splitlines())


@pytest.mark.parametrize(
    "marker",
    [
        "{__import__('os').system('x')}",
        "{unknown}",
        "{stage.later.output}",
        "{examples:21}",
    ],
)
def test_reject_unsafe_or_unbound_placeholders(marker):
    content = bundled_annotation_prompt().replace("{intent}", marker)
    with pytest.raises(ValueError):
        parse_prompt_set(content)


def test_placeholder_parser_preserves_repeated_safe_values():
    assert placeholders("{intent} and {examples:2} then {intent}") == (
        ("intent", None),
        ("examples", 2),
        ("intent", None),
    )


def test_v2_task_qualified_examples_bind_both_pools_and_preserve_legacy_annotation():
    prompt = PromptSet.model_validate(
        {
            "schema_version": 2,
            "id": "mixed_examples",
            "stages": [
                {
                    "id": "plan",
                    "parser": "plan",
                    "validator": "plan",
                    "messages": [
                        {
                            "role": "user",
                            "template": (
                                "{examples} {examples.annotation:1} {examples.datamodel:2}"
                            ),
                        }
                    ],
                }
            ],
        }
    )
    assert example_markers(prompt) == {
        "annotation": (None, 1),
        "datamodel": (2,),
    }
    rendered = render_messages(
        prompt,
        "plan",
        {},
        examples=("legacy annotation",),
        example_groups={
            "annotation": ("typed annotation",),
            "datamodel": ("model one", "model two"),
        },
    )[0][1]
    assert rendered == "legacy annotation typed annotation model one\n\nmodel two"


@pytest.mark.parametrize("marker", ["{examples.datamodel}", "{examples.unknown:1}"])
def test_typed_example_marker_needs_known_task_and_explicit_v2_count(marker):
    with pytest.raises(ValueError):
        PromptSet.model_validate(
            {
                "schema_version": 2,
                "id": "bad_examples",
                "stages": [
                    {
                        "id": "plan",
                        "parser": "plan",
                        "validator": "plan",
                        "messages": [{"role": "user", "template": marker}],
                    }
                ],
            }
        )


def test_named_block_expands_before_typed_binding_and_existing_render():
    prompt = PromptSet.model_validate(
        {
            "schema_version": 2,
            "id": "blocks",
            "blocks": {"context": "Intent: {intent}; decision: {input.cqs}"},
            "stages": [
                {
                    "id": "cq",
                    "parser": "cq",
                    "validator": "cq",
                    "inputs": {"cqs": "prepared.cqs"},
                    "messages": [
                        {"role": "system", "template": "{block.context}"},
                        {
                            "role": "user",
                            "template": 'JSON {{"ok": true}} {examples:2}',
                        },
                    ],
                }
            ],
        }
    )
    assert stage_placeholders(prompt, "cq") == (
        ("intent", None),
        ("input.cqs", None),
        ("examples", 2),
    )
    assert expanded_stage_messages(prompt, "cq")[0].template == (
        "Intent: {intent}; decision: {input.cqs}"
    )
    assert render_messages(
        prompt,
        "cq",
        {"intent": "People", "input.cqs": "Q1"},
        examples=("first", "second", "third"),
    ) == (
        ("system", "Intent: People; decision: Q1"),
        ("user", 'JSON {"ok": true} first\n\nsecond'),
    )


@pytest.mark.parametrize(
    "blocks,message",
    [
        ({"context": "{intent}"}, "{block.context:2}"),
        ({"context": "{unknown}"}, "{intent}"),
        ({"context": "{block.other}"}, "{intent}"),
        ({"context": "{examples:21}"}, "{intent}"),
        ({"context": "{unsafe.call()}"}, "{intent}"),
    ],
)
def test_reject_counted_block_and_invalid_unused_block(blocks, message):
    with pytest.raises(ValueError):
        PromptSet.model_validate(
            {
                "schema_version": 2,
                "id": "blocks",
                "blocks": blocks,
                "stages": [
                    {
                        "id": "cq",
                        "parser": "cq",
                        "validator": "cq",
                        "messages": [{"role": "user", "template": message}],
                    }
                ],
            }
        )


def test_repeated_block_expansion_is_bounded_before_rendering():
    with pytest.raises(ValidationError) as failure:
        PromptSet.model_validate(
            {
                "schema_version": 2,
                "id": "blocks",
                "blocks": {"context": "A" * 100},
                "stages": [
                    {
                        "id": "cq",
                        "parser": "cq",
                        "validator": "cq",
                        "messages": [
                            {"role": "user", "template": "{block.context}" * 1500}
                        ],
                    }
                ],
            }
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }


def test_pinned_git_prompt_uses_exact_commit_and_verified_bytes(monkeypatch):
    requested = []

    class Reader:
        def read_pinned_file(self, repository, commit_sha, path):
            requested.append((repository, commit_sha, path))
            return PinnedSource(
                repository=repository,
                commit_sha=commit_sha,
                path=path,
                content=bundled_annotation_prompt().encode(),
            )

    monkeypatch.setattr(
        "datamodel_workflow.runtime.snapshots.get_snapshot_source", lambda: Reader()
    )
    assert parse_prompt_set(read_pinned_prompt(source())).id == "rg_annotation_v1"
    assert requested == [
        ("HisQu/Prompts", "a" * 40, "prompts/personal/one/rg_annotation_v1.yaml")
    ]


@pytest.mark.asyncio
async def test_personal_writer_requires_owner_and_valid_template():
    writes = []

    async def writer(prompt_source, content):
        writes.append((prompt_source, content))

    content = bundled_annotation_prompt()
    with pytest.raises(PermissionError):
        await save_personal_prompt(
            actor_id="two", source=source(), content=content, writer=writer
        )
    with pytest.raises(PermissionError):
        await save_personal_prompt(
            actor_id="one",
            source=source("default", None),
            content=content,
            writer=writer,
        )
    assert writes == []
    result = await save_personal_prompt(
        actor_id="one", source=source(), content=content, writer=writer
    )
    assert result.id == "rg_annotation_v1"
    assert writes == [(source(), content)]


def test_personal_git_write_returns_exact_new_commit_and_blob(monkeypatch):
    content = bundled_annotation_prompt()
    calls = []

    def put(*args, **kwargs):
        calls.append((args, kwargs))
        return {
            "commit": {"sha": "e" * 40},
            "content": {"sha": git_blob_sha(content.encode("utf-8"))},
        }

    monkeypatch.setattr("datamodel_workflow.runtime.github.put_github_file", put)
    receipt = write_personal_branch(
        "HisQu/Prompts",
        "prompt-edits",
        personal_prompt_path("alice", "rg_annotation_v1"),
        content,
        "b" * 40,
    )
    assert receipt.commit_sha == "e" * 40
    assert receipt.blob_sha == git_blob_sha(content.encode("utf-8"))
    assert calls[0][1] == {"branch": "prompt-edits", "sha": "b" * 40}

    unverified = {"commit": {"sha": "e" * 40}, "content": {"sha": "f" * 40}}

    def put_unverified(*args, **kwargs):
        calls.append((args, kwargs))
        return unverified

    monkeypatch.setattr(
        "datamodel_workflow.runtime.github.put_github_file", put_unverified
    )
    with pytest.raises(IntegrityViolation) as failure:
        write_personal_branch(
            "HisQu/Prompts",
            "prompt-edits",
            personal_prompt_path("alice", "rg_annotation_v1"),
            content,
            None,
        )
    assert failure.value.code == "integrity_violation"
    assert len(calls) == 2
    assert calls[-1][0][2] == content
    assert calls[-1][1] == {"branch": "prompt-edits", "sha": None}
    assert unverified["content"]["sha"] != git_blob_sha(content.encode("utf-8"))


def test_shared_github_writer_uses_bounded_timeout_and_blob_cas(monkeypatch):
    from datamodel_workflow.runtime import github as github_io

    calls = []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"commit": {"sha": "e" * 40}}

    def put(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(github_io, "get_github_write_headers", lambda: {})
    monkeypatch.setattr(github_io.requests, "put", put)
    monkeypatch.setattr(
        github_io, "invalidate_snapshot_refs", lambda *args, **kwargs: None
    )
    result = github_io.put_github_file(
        "Prompts",
        "prompts/a.yaml",
        "text",
        "update",
        branch="prompt-edits",
        sha="b" * 40,
    )
    assert result["commit"]["sha"] == "e" * 40
    assert calls[0][1]["timeout"] == (5, 30)
    assert calls[0][1]["json"]["sha"] == "b" * 40
    assert calls[0][1]["json"]["branch"] == "prompt-edits"


def test_missing_inline_block_is_a_recipe_validation_error() -> None:
    with pytest.raises(ValidationError) as failure:
        PromptSet.model_validate(
            {
                "schema_version": 2,
                "id": "missing_block",
                "stages": [
                    {
                        "id": "cq",
                        "parser": "cq",
                        "validator": "cq",
                        "messages": [{"role": "user", "template": "{block.absent}"}],
                    }
                ],
            }
        )
    assert {(error["type"], error["loc"]) for error in failure.value.errors()} == {
        ("value_error", ())
    }
