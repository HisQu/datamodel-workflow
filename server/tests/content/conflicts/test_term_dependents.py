"""What other modules keep that uses a data-model term a change set really changes (#247):
the review lists it beside the examples and questions, by the conflict check's term rule.
Module D is a stand-in here; its own answer is tested in test_knowledge_impact.py.
Fictional ontologies only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.reviews import (
    ConflictLevel,
    FindingKind,
    TermDependent,
    findings_beside,
)
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import VersionRef
from tests.content.conflicts.test_conflict_check import CORE, EX, _conflicts_of

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.reviews import ConflictCheckRun, DependentFinding
    from tests.content.in_memory_records import InMemoryContentRecords

RESULT: Final = "fictional-thread#7"
USED: Final = frozenset({f"{EX}Monk", f"{EX}Monastery"})
DOCUMENT: Final = VersionRef.parse(f"{ItemId.generate()}@{'1' * 40}")


class _AcceptedResult:
    """Stands in for module D: one accepted result that uses ex:Monk and ex:Monastery."""

    async def dependents_using(
        self,
        project_id: ProjectId,  # noqa: ARG002 - one project here
        terms: frozenset[str],
    ) -> list[TermDependent]:
        used = terms & USED
        return [TermDependent("data", "result", RESULT, DOCUMENT, used)] if used else []


async def _dependents(
    content: ContentModule, run: ConflictCheckRun
) -> tuple[DependentFinding, ...]:
    content.impact.add_term_source(_AcceptedResult())
    return await content.impact.term_dependents(ProjectId.generate(), run)


@pytest.mark.asyncio
async def test_an_update_that_only_adds_a_subclass_lists_no_result(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    additive = CORE + 'ex:Abbot a owl:Class ; rdfs:label "Abbot"@en ; rdfs:subClassOf ex:Monk .\n'
    run = await _conflicts_of(content_module, content_records, additive)

    assert await _dependents(content_module, run) == ()


@pytest.mark.asyncio
async def test_renaming_a_used_class_lists_the_result_at_the_examples_level(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    run = await _conflicts_of(
        content_module, content_records, CORE.replace("ex:Monk", "ex:Monastic")
    )

    dependents = await _dependents(content_module, run)

    assert [(f.dependent.identifier, f.term, f.level) for f in dependents] == [
        (RESULT, f"{EX}Monk", ConflictLevel.CONFLICT)
    ]
    assert dependents[0].renamed_to == f"{EX}Monastic"
    assert dependents[0].dependent.document == DOCUMENT


@pytest.mark.asyncio
async def test_a_changed_term_only_a_result_uses_is_no_longer_listed_as_unused(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    # A definition: a relabelling alone tells nothing that uses the term (reviews.md R-5).
    defined = CORE.replace(
        'rdfs:label "Monastery"@en', 'rdfs:label "Monastery"@en ; rdfs:comment "A house."@en'
    )
    run = await _conflicts_of(content_module, content_records, defined)
    unused = [f for f in run.outcome.findings if f.kind is FindingKind.UNUSED_TERM_CHANGED]
    assert [f.term for f in unused] == [f"{EX}Monastery"]

    dependents = await _dependents(content_module, run)

    assert [f.term for f in dependents] == [f"{EX}Monastery"]
    assert findings_beside(run.outcome, dependents) == tuple(
        f for f in run.outcome.findings if f not in unused
    )
