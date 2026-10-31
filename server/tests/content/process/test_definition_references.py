"""What a definition depends on (PG-5): its exact pins, read from the fields its format types
as references and moved by one owner, so a rewrite moves exactly what a run reads. Prose and
opaque artifact content that mention a version are no dependency. Fictional values only."""

from __future__ import annotations

from typing import Final

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_references import (
    ReferencePurpose,
    repinned,
    structured_references,
)
from dmw.content.process.workflows import WorkflowContent

OLD: Final = "019a1111-0000-7000-8000-000000000001@" + "1" * 40
NEW: Final = "019a1111-0000-7000-8000-000000000001@" + "2" * 40
SOURCE: Final = "019a1111-0000-7000-8000-000000000002@" + "3" * 40
GENERAL: Final = "019a1111-0000-7000-8000-000000000003@" + "4" * 40
TYPES: Final = core_types()
EVERY: Final = ReferencePurpose.EVERY
RUN: Final = ReferencePurpose.RUN


def _workflow(pin: str) -> WorkflowContent:
    """A Workflow running the step version `pin`, whose description mentions `OLD`."""
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Name it",
            "description": f"Was {OLD} before.",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "name",
                    "step": pin,
                    "role": "main",
                    "start": "on_request",
                    "input_bindings": {},
                }
            ],
            "exports": {},
            "derived_from": None,
        }
    )


def _citation(source: str, general: str) -> ArtifactContent:
    """An artifact made from `source`, a kind of `general`, whose content cites `OLD`."""
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional citation",
            "media_type": "application/json",
            "schema": "fictional-citation/1",
            "derived_from": [source],
            "content": {"citation": OLD},
            "kind_of": general,
        }
    )


def test_repinning_moves_exactly_the_references_a_definition_reads() -> None:
    """Spec: PG-5, ADR-0032 D8: a Workflow's step is a pin; its prose and an artifact's
    content name no dependency, whatever they mention."""
    workflow = _workflow(OLD)

    assert list(structured_references(workflow, {}, purpose=EVERY, types=TYPES)) == [
        ("steps[0].step", OLD)
    ]
    assert repinned(workflow, {OLD: NEW}, purpose=EVERY, types=TYPES) == _workflow(NEW)
    assert [
        path
        for path, _ in structured_references(
            _citation(SOURCE, GENERAL), {}, purpose=EVERY, types=TYPES
        )
    ] == ["derived_from[0]", "kind_of"]


def test_what_a_run_executes_moves_but_where_an_item_comes_from_stays() -> None:
    """Spec: PK-12 brief item 2 (map W6): every reading names lineage, but a run's reading and
    its repinning leave `derived_from` and `kind_of` as they are, so a derived consumer keeps
    its exact source."""
    citation = _citation(SOURCE, GENERAL)
    moves = {SOURCE: OLD, GENERAL: OLD}

    assert list(structured_references(citation, {}, purpose=RUN, types=TYPES)) == []
    assert repinned(citation, moves, purpose=RUN, types=TYPES) == citation
    assert repinned(citation, moves, purpose=EVERY, types=TYPES) == _citation(OLD, OLD)
