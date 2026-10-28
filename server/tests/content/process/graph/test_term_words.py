"""The words the web app names terms by (V23, AR-07): served from the DMW process ontology,
in English and German, never from a copy in the web app."""

from __future__ import annotations

from typing import get_args

from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.term_words import packaged_term_words
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.steps import StepDefinition


def test_every_term_and_literal_type_is_served_with_an_english_and_a_german_label() -> None:
    words = packaged_term_words()
    served = {term.iri: {label.language for label in term.labels} for term in words.terms}
    expected = {f"{PROCESS_NAMESPACE}{name}" for name in DMWP.declared} | set(DMWP.literal_types)
    assert set(served) == expected
    assert [iri for iri, languages in served.items() if not {"en", "de"} <= languages] == []


def test_every_item_kind_and_step_kind_is_served_with_its_class() -> None:
    words = packaged_term_words()
    assert dict(words.item_kinds) == {kind: iri.value for kind, iri in KIND_CLASSES.items()}
    union, _discriminator = get_args(StepDefinition.__value__)
    step_kinds = {get_args(model.model_fields["kind"].annotation)[0] for model in get_args(union)}
    assert set(words.step_kinds) == step_kinds
    served = {term.iri for term in words.terms}
    assert set(words.step_kinds.values()) <= served


def test_a_step_kind_is_named_by_its_preferred_label_not_its_class_name() -> None:
    """F95, W-09: a Workflow card says "agent step", not "agent step definition"; the class's
    rdfs:label stays its exact name."""
    words = packaged_term_words()
    labels = {
        term.iri: {label.language: label.text for label in term.labels} for term in words.terms
    }
    assert {kind: labels[iri] for kind, iri in words.step_kinds.items()} == {
        "agent": {"en": "agent step", "de": "Agentenschritt"},
        "human": {"en": "person step", "de": "Personenschritt"},
        "talk": {"en": "talk step", "de": "Gesprächsschritt"},
        "tool": {"en": "tool step", "de": "Werkzeugschritt"},
    }
