"""What a definition depends on (PG-5): its exact pins in structured fields, read and moved by
one owner, so a rewrite moves exactly what a run reads. Prose, code and opaque artifact
content that mention a version are no dependency. Fictional values only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_references import (
    ReferencePurpose,
    repinned,
    structured_references,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

OLD: Final = "019a1111-0000-7000-8000-000000000001@" + "1" * 40
NEW: Final = "019a1111-0000-7000-8000-000000000001@" + "2" * 40


def _definition(pin: str) -> dict[str, JsonValue]:
    """A step pin to `pin`; prose, code and opaque content that mention `OLD`."""
    return {
        "description": f"Was {OLD} before.",
        "instructions": OLD,
        "steps": [{"key": "name", "step": pin}],
        "code": f"PIN = {OLD!r}",
        "content": {"citation": OLD},
    }


def test_repinning_moves_exactly_the_references_a_definition_reads() -> None:
    assert list(structured_references(_definition(OLD), {})) == [("steps[0].step", OLD)]
    assert repinned(_definition(OLD), {OLD: NEW}) == _definition(NEW)


def test_what_a_run_executes_moves_but_where_an_item_comes_from_stays() -> None:
    """Spec: PK-12 brief item 2 (map W6): every reading still names lineage, but a run's
    reading and its repinning leave `derived_from` and `kind_of` as they are, so a derived
    consumer keeps its exact source."""
    value: dict[str, JsonValue] = {
        **_definition(OLD),
        "derived_from": [OLD],
        "kind_of": OLD,
    }
    assert [path for path, _ in structured_references(value, {})] == [
        "steps[0].step",
        "derived_from[0]",
        "kind_of",
    ]
    run = ReferencePurpose.RUN
    assert list(structured_references(value, {}, purpose=run)) == [("steps[0].step", OLD)]
    assert repinned(value, {OLD: NEW}, purpose=run) == {
        **_definition(NEW),
        "derived_from": [OLD],
        "kind_of": OLD,
    }
