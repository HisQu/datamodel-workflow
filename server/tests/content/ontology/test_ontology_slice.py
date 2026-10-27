"""The ontology slice for an entry (content D-19): what anchors it and what the boundary
adds."""

from __future__ import annotations

from dataclasses import replace

from dmw.content.ontology.slice.model import (
    AnnotationEvidence,
    ExampleEvidence,
    Signal,
    SliceRequest,
    SliceStatus,
    SliceTerm,
    Tier,
)
from dmw.content.ontology.slice.render import slice_text
from dmw.content.ontology.slice.selection import select_ontology_slice, slice_index
from dmw.content.ontology.slice.surfaces import TextUnit
from tests.content.ontology.register_fixture import EX, TRIGGER, WRITTEN, register_model

PROPERTIES = (TRIGGER, WRITTEN)
NO_BREAK_SPACE = chr(0xA0)
ENTRY = f"Frater Iohannes monach.{NO_BREAK_SPACE}mon. s. Petri dioc. Nemo rem. plen. V 12 vel L"
EXPANDED = "Frater Iohannes monachus monasterium s Petri diocesis Nemo remissio plena V 12 vel L"
UNITS = (
    TextUnit(text=ENTRY, segment="1", expanded=False),
    TextUnit(text=EXPANDED, segment="1", expanded=True),
)


def _tiers(terms: tuple[SliceTerm, ...]) -> dict[str, Tier]:
    return {e.term.iri: e.tier for e in terms}


def test_triggers_anchor_terms_and_keep_original_spans() -> None:
    selected = select_ontology_slice(slice_index(register_model(), PROPERTIES), SliceRequest(UNITS))
    tiers = _tiers(selected.terms)
    for name in ("Monk", "Monastery", "Diocese", "Indulgence", "VaticanRegister"):
        assert tiers[f"{EX}{name}"] is Tier.ANCHOR, name
    monk = next(e for e in selected.terms if e.term.iri == f"{EX}Monk")
    lexical = next(r for r in monk.reasons if r.signal is Signal.LEXICAL and r.unit == 0)
    assert lexical.start is not None
    assert ENTRY[lexical.start : lexical.end] == "monach."
    # A short form is case-sensitive: "V" anchors the register, "vel" names nothing.
    assert not any("'v" in r.detail for e in selected.terms for r in e.reasons)
    assert selected.status is SliceStatus.COMPLETE


def test_boundary_adds_parents_types_bridges_and_own_properties() -> None:
    index = slice_index(register_model(), PROPERTIES)
    selected = select_ontology_slice(index, SliceRequest(UNITS))
    tiers = _tiers(selected.terms)
    for name in ("Cleric", "Person", "Agent", "Place", "Grant", "Register", "Source"):
        assert tiers[f"{EX}{name}"] is Tier.STRUCTURE, name
    for name in ("livesIn", "belongsTo", "hasDate", "hasSource", "hasRecipient"):
        assert tiers[f"{EX}{name}"] is Tier.RELATION, name
    text = slice_text(selected, index.names, index.graph, version=None)
    assert "## Anchors" in text
    assert "ex:Monk" in text


def test_annotation_quotes_specialise_inside_the_label_subtree_only() -> None:
    request = SliceRequest(
        units=(),
        annotations=(
            AnnotationEvidence(quote="abb.", label="Person", term=f"{EX}Person"),
            AnnotationEvidence(quote="dioc.", label="Person", term=f"{EX}Person"),
            AnnotationEvidence(quote="xyz", label="Unknown", term=None),
        ),
    )
    selected = select_ontology_slice(slice_index(register_model(), PROPERTIES), request)
    reasons = {e.term.iri: {r.signal for r in e.reasons} for e in selected.terms}
    assert Signal.ANNOTATION_QUOTE in reasons[f"{EX}Abbot"]
    assert Signal.ANNOTATION_QUOTE not in reasons.get(f"{EX}Diocese", set())
    assert any("xyz" in item for item in selected.uncovered)


def test_examples_anchor_what_half_of_them_use_and_are_recorded() -> None:
    examples = (
        ExampleEvidence("ex-a", frozenset({f"{EX}hasRecipient", f"{EX}Abbot"}), "v2"),
        ExampleEvidence("ex-b", frozenset({f"{EX}hasRecipient"}), "v2"),
    )
    request = SliceRequest(units=(), similar_examples=examples)
    selected = select_ontology_slice(slice_index(register_model(), PROPERTIES), request)
    tiers = _tiers(selected.terms)
    assert tiers[f"{EX}hasRecipient"] is Tier.ANCHOR
    assert tiers[f"{EX}Abbot"] is Tier.ANCHOR  # one of two is half
    assert selected.example_uses == examples


def test_a_form_three_terms_share_names_candidates_not_anchors() -> None:
    unit = TextUnit(text="Petrus ord. s. Ben.", segment=None, expanded=False)
    selected = select_ontology_slice(
        slice_index(register_model(), PROPERTIES), SliceRequest(units=(unit,))
    )
    assert selected.status is SliceStatus.NO_EVIDENCE
    assert {c.iri for c in selected.candidates} == {f"{EX}Cleric", f"{EX}Monk", f"{EX}Abbot"}


def test_a_retired_term_is_never_offered() -> None:
    model = register_model()
    assert model.terms[f"{EX}FormerAbbot"].deprecated
    unit = TextUnit(text="Petrus olim abb. mon.", segment=None, expanded=False)
    selected = select_ontology_slice(slice_index(model, PROPERTIES), SliceRequest(units=(unit,)))
    assert f"{EX}FormerAbbot" not in selected.iris()
    assert f"{EX}FormerAbbot" not in {c.iri for c in selected.candidates}
    assert f"{EX}Monastery" in selected.iris()
    assert _tiers(selected.terms)[f"{EX}Abbot"] is Tier.ANCHOR  # "abb." inside it still counts


def test_review_round_one_regressions() -> None:
    """Sol round 1, S1 to S4: an undeclared parent, a form that is one term's label and
    another's trigger, a longer form outside the annotation's subtree, a union domain."""
    index = slice_index(register_model(), PROPERTIES)
    # S1: Agent's parent is declared nowhere; it is left out, not dereferenced.
    selected = select_ontology_slice(index, SliceRequest(UNITS))
    assert "http://example.invalid/other#Entity" not in selected.iris()
    # S2: "mon." is Monastery's trigger and Mountain's label; both are named.
    tiers = _tiers(selected.terms)
    assert tiers[f"{EX}Monastery"] is Tier.ANCHOR
    assert tiers[f"{EX}Mountain"] is Tier.ANCHOR
    # S3: inside Person's subtree "rem. plen." names nothing, so "rem." names the Remitter.
    quoted = select_ontology_slice(
        index,
        SliceRequest(
            units=(),
            annotations=(
                AnnotationEvidence(quote="rem. plen.", label="Person", term=f"{EX}Person"),
            ),
        ),
    )
    assert _tiers(quoted.terms)[f"{EX}Remitter"] is Tier.ANCHOR
    # S4: the card of belongsTo lists both members of its union domain.
    text = slice_text(selected, index.names, index.graph, version=None)
    belongs = next(
        line for line in text.splitlines() if "domain ex:" in line and "ex:Diocese" in line
    )
    assert "ex:Cleric" in belongs
    assert "ex:Monastery" in belongs


def test_retired_terms_stay_out_of_the_boundary_and_the_cards() -> None:
    """Sol round 2, N1: a retired parent, property or end is never offered."""
    model = register_model()
    retired = {f"{EX}Cleric", f"{EX}livesIn", f"{EX}Diocese"}
    model = type(model)(
        modules=model.modules,
        triples=model.triples,
        terms={i: replace(t, deprecated=i in retired) for i, t in model.terms.items()},
    )
    index = slice_index(model, PROPERTIES)
    selected = select_ontology_slice(index, SliceRequest(UNITS))
    assert not retired & set(selected.iris())
    text = slice_text(selected, index.names, index.graph, version=None)
    assert "ex:Cleric" not in text
