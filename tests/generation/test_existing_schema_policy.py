"""Existing-schema mode narrows proposals without changing the shared checker."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_context, modelling_target
from datamodel_workflow.generation.checking import DraftEditScope

from dataclasses import replace

from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.generation.modelling import (
    prepare_modelling,
    renderable_modelling_stage_messages,
)
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from datamodel_workflow.validation.checker import run_check
from datamodel_workflow.core.content_hash import utf8_sha256
from tests.support.modelling import (
    EX,
    SOURCE,
    modelling_base,
    modelling_inputs,
    rdf_input,
)


def test_old_prepared_input_hash_and_context_serialization_are_unchanged() -> None:
    inputs = modelling_inputs()
    prepared = prepare_modelling(
        inputs, prompt_yaml=bundled_modelling_prompt(), source=SOURCE
    )
    assert "context_choice" not in inputs.context.model_dump(mode="json")
    assert prepared.input_sha256 == utf8_sha256(inputs.model_dump_json())
    prior_choice = WorkflowContextChoice(
        knowledge_mode="ranked",
        example_count=0,
        interpretation_allowed=False,
    )
    assert prior_choice.model_dump_json() == (
        '{"knowledge_mode":"ranked","example_count":0,"interpretation_allowed":false}'
    )
    selected = WorkflowContextChoice(schema_term_mode="existing_only")
    assert selected.model_dump(mode="json")["schema_term_mode"] == "existing_only"


def test_existing_only_instruction_is_in_the_frozen_rendered_preview() -> None:
    inputs = modelling_inputs(
        context=modelling_context(
            context_choice=WorkflowContextChoice(schema_term_mode="existing_only")
        ),
        target=modelling_target(
            edit=DraftEditScope(
                **{
                    **modelling_target().edit.model_dump(),
                    "schema_term_mode": "existing_only",
                }
            )
        ),
    )
    prepared = prepare_modelling(
        inputs, prompt_yaml=bundled_modelling_prompt(), source=SOURCE
    )
    stages = renderable_modelling_stage_messages(prepared)
    assert "Do not propose new schema terms" in "\n".join(
        message.content for _, _, messages in stages for message in messages
    )


def test_shared_checker_rejects_undeclared_abox_schema_but_accepts_new_individual() -> (
    None
):
    base = modelling_base()
    source = rdf_input(
        "source.ttl", f"<https://example.org/new-individual> a <{EX}Petition> ."
    )
    clean = run_check(
        replace(base, abox=source, accepted_examples=(), cqs=(), manifest_json=None),
        bounded_executor=run_bounded,
    )
    assert clean.vocabulary.status == "passed"
    for triple in (
        f"<https://example.org/new-individual> a <{EX}UnknownClass> .",
        f"<https://example.org/new-individual> <{EX}unknownPredicate> <https://example.org/other> .",
    ):
        report = run_check(
            replace(
                base,
                abox=rdf_input("source.ttl", triple),
                accepted_examples=(),
                cqs=(),
                manifest_json=None,
            ),
            bounded_executor=run_bounded,
        )
        assert report.vocabulary.status == "failed"
