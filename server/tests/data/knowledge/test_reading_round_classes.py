"""Spec: a reading round's error types by kind of unit (the owner, 14 Dec: "each error class can
only be at their attached ones, and we have one other that always works"). An error type's label
names the classes it attaches to; it is offered, and taken, only on a statement whose units are
of one of them. MongoDB; fictional facts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.data import InstanceDataFacts, RecordedStatement, Verdict
from dmw.kernel.errors import DmwError, ErrorCode
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import _first
from tests.data.knowledge.test_reading_rounds import (
    ADA_READER,
    ERROR_TYPES,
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
