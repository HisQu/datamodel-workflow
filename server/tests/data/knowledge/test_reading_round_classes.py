"""Spec: a reading round's error types by kind of unit (the owner, 14 Dec: "each error class can
only be at their attached ones, and we have one other that always works"). An error type's label
names the classes it attaches to; it is offered, and taken, only on a statement whose units are
of one of them. MongoDB; fictional facts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.data import InstanceDataFacts, RecordedStatement, Verdict
from dmw.data.knowledge.graphs.instance_assertions import named_triples
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import _first
from tests.data.knowledge.test_reading_rounds import (
    ADA_READER,
    ERROR_TYPES,
    LEAD,
    NO_TERMS,
    _Classes,
    _opened,
    _statement,
    knowledge,
)

if TYPE_CHECKING:
    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

__all__ = ["knowledge"]
"""The fixture, shared with the round's other tests."""

TERMS: Final = "http://example.invalid/fictional#"
RDF_TYPE_IRI: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"


def _typed(*lines: tuple[str, str, str]) -> RecordedStatement:
    return _statement("unused").model_copy(
        update={"triples": tuple(f"<urn:dmw:entity:{s}> {p} {o} ." for s, p, o in lines)}
    )


async def test_an_error_type_is_offered_and_taken_only_on_the_units_it_is_attached_to(
    knowledge: KnowledgeData,
) -> None:
    """The owner, 14 Dec: "each error class can only be at their attached ones, and we have one
    other that always works". An error type whose label names ontology terms applies to a
    statement where a subject it speaks about is of one of them, or of a class under one in the
    data model; the project's statement class is every statement's, so a type attached to it
    (the marked words) applies everywhere; one that names no terms applies everywhere."""
    statement_class = knowledge.extractions.statement_class(fictional.PROJECT)
    entity, claim = f"{TERMS}Entity", f"{TERMS}Act"
    classes = _Classes(
        {
            "span": frozenset({statement_class}),
            "kind": frozenset({entity}),
            "role": frozenset({claim}),
            "other": frozenset(),
        },
        {f"{TERMS}Person": (entity,), f"{TERMS}Benefice": (entity,), f"{TERMS}Grant": (claim,)},
    )
    person = _typed(("ada", RDF_TYPE_IRI, f"<{TERMS}Person>"), ("ada", f"<{TERMS}name>", '"Ada"'))
    grant = _typed(
        ("grant", RDF_TYPE_IRI, f"<{TERMS}Grant>"),
        ("grant", f"<{TERMS}petitioner>", "<urn:dmw:entity:ada>"),
    )
    # The grant's type is said by the statement above: a statement's subjects are typed by
    # the whole document. The benefice nested in it makes the card of both kinds.
    nested = _typed(
        ("grant", f"<{TERMS}benefice>", "<urn:dmw:entity:church>"),
        ("church", RDF_TYPE_IRI, f"<{TERMS}Benefice>"),
    )
    facts = _first().model_copy(
        update={
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION, statements=(person, grant, nested)
            )
        }
    )
    error_types = ERROR_TYPES.model_copy(update={"keys": ("span", "kind", "role", "other")})
    opened = await _opened(knowledge, facts, error_types=error_types)
    rounds = knowledge.reading_rounds

    seen = await rounds.item(opened.round_id, ADA_READER, 1, classes)

    assert seen.applying == {
        1: ("span", "kind", "other"),
        2: ("span", "role", "other"),
        3: ("span", "kind", "role", "other"),
    }
    with pytest.raises(DmwError) as refused:
        await rounds.judge(
            opened.round_id,
            ADA_READER,
            1,
            1,
            Verdict.REFUSE,
            error_type="role",
            comment="",
            classes=classes,
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["reason"] == "error_type_not_applicable"
    taken = await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        3,
        Verdict.REFUSE,
        error_type="role",
        comment="",
        classes=classes,
    )
    assert taken.error_type == "role"


async def test_the_export_says_which_cards_a_statement_builds_on_and_its_marked_passages(
    knowledge: KnowledgeData,
) -> None:
    """The owner, 14 Dec 11:40: an error is marked once, at the unit where it lies; what follows
    for the units that build on it is computed in the analysis. So each row names the cards its
    statement builds on: those that introduce (type) an individual it names without typing it
    itself; and it counts the statement's marked passages. Nothing is stored for either."""
    person = _typed(("ada", RDF_TYPE_IRI, f"<{TERMS}Person>"), ("ada", f"<{TERMS}name>", '"Ada"'))
    grant = _typed(
        ("grant", RDF_TYPE_IRI, f"<{TERMS}Grant>"),
        ("grant", f"<{TERMS}petitioner>", "<urn:dmw:entity:ada>"),
    )
    nested = _typed(
        ("grant", f"<{TERMS}benefice>", "<urn:dmw:entity:church>"),
        ("church", RDF_TYPE_IRI, f"<{TERMS}Benefice>"),
    )
    nested = nested.model_copy(update={"evidence": nested.evidence * 2})
    facts = _first().model_copy(
        update={
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION, statements=(person, grant, nested)
            )
        }
    )
    opened = await _opened(knowledge, facts)
    rounds = knowledge.reading_rounds
    await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        1,
        Verdict.ACCEPT,
        error_type=None,
        comment="",
        classes=NO_TERMS,
    )

    rows = (await rounds.export(opened.round_id, LEAD)).statements

    shapes = {(row.statement, row.builds_on, row.passages) for row in rows}
    assert shapes == {(1, "", 1), (2, "1", 1), (3, "2", 2)}


async def test_a_mark_error_is_reported_at_the_mention_or_attestation_not_at_the_entity(
    knowledge: KnowledgeData,
) -> None:
    """The owner, 15 Dec: "why are M thigns at entities not at their attestation". A node the
    project's view lays out as evidence (an attestation, a mention) is a part of its statement an
    error is reported on, with the error types attached to its own kind; the entity's card no
    longer offers them. A statement that is only a mention is that part, judged as a statement.
    A part is never judged right or "cannot judge", and only a reported error is an export row:
    an unreported part counts as no error found there by that reader."""
    mention, attestation, entity = f"{TERMS}Mention", f"{TERMS}Attestation", f"{TERMS}Entity"
    classes = _Classes(
        {
            "span": frozenset({mention, attestation}),
            "kind": frozenset({entity}),
            "other": frozenset(),
        },
        {f"{TERMS}Person": (entity,), f"{TERMS}ExplicitMention": (mention,)},
        frozenset({mention, attestation}),
    )
    person = _typed(
        ("ada", RDF_TYPE_IRI, f"<{TERMS}Person>"),
        ("att", RDF_TYPE_IRI, f"<{TERMS}Attestation>"),
        ("att", f"<{TERMS}attests>", "<urn:dmw:entity:ada>"),
    )
    named = _typed(
        ("m1", RDF_TYPE_IRI, f"<{TERMS}ExplicitMention>"),
        ("m1", f"<{TERMS}refersTo>", "<urn:dmw:entity:att>"),
    )
    facts = _first().model_copy(
        update={
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION, statements=(person, named)
            )
        }
    )
    error_types = ERROR_TYPES.model_copy(update={"keys": ("span", "kind", "other")})
    opened = await _opened(knowledge, facts, error_types=error_types)
    rounds = knowledge.reading_rounds
    # By the IRI the regest view shows the attestation under (Q-118), which the reader's page
    # asks by; the agent's local name `entity:att` is never shown.
    shown = named_triples(facts, knowledge.iris)[0]
    part = next(s.value for s, _, kind in shown if kind == Iri(attestation))

    seen = await rounds.item(opened.round_id, ADA_READER, 1, classes)

    assert seen.applying == {1: ("kind", "other"), 2: ("span", "other")}
    assert seen.parts == {1: {part: ("span",)}, 2: {}}

    async def report(verdict: Verdict, error_type: str | None, at: str | None = part) -> None:
        await rounds.judge(
            opened.round_id,
            ADA_READER,
            1,
            1,
            verdict,
            error_type=error_type,
            comment="unsure",
            classes=classes,
            part=at,
        )

    for verdict, error_type, at in (
        (Verdict.CANNOT_JUDGE, None, part),
        (Verdict.REFUSE, "kind", part),
        (Verdict.REFUSE, "span", "urn:dmw:entity:ada"),
    ):
        with pytest.raises(DmwError) as refused:
            await report(verdict, error_type, at)
        assert refused.value.code is ErrorCode.INVALID_VALUE
    await report(Verdict.REFUSE, "span")

    async def reported() -> set[tuple[int, str, str, str, str]]:
        rows = (await rounds.export(opened.round_id, LEAD)).statements
        return {(r.statement, r.part, r.part_kind, r.verdict, r.error_type) for r in rows if r.part}

    assert await reported() == {(1, part, f"{TERMS}Attestation", "refuse", "span")}
    assert (await rounds.view(opened.round_id, ADA_READER)).judged == {}
    await report(Verdict.ACCEPT, None)
    assert await reported() == set()
