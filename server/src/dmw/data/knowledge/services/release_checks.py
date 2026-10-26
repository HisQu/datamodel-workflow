"""Check a release as a whole before it is frozen (D4, accepted by Johannes 2026-10-26):
"SHACL and RDF rules are the semantic layer … They are the main gate".

1. **One model version.** Every member is checked against the project's newest merged
   model version, whichever version it was made against. A member made against an older
   one is checked again, never upgraded silently: if it fails, the report says which
   member, against which version, and why.
2. **Each member** passes module B's checks for submitted instance data (K-9): the model's
   terms, then its shapes and its pinned libraries' shapes. The shapes run on the member as
   it is published, with its stable IRIs, so a shape that reads IRIs (`sh:pattern`,
   `sh:targetNode`) judges the frozen RDF, not the working-state `urn:dmw:entity:` names.
   An annotation result states nothing of the model, so there is nothing to check
   (`no_instance_data`).
3. **The whole.** The consistency checks run on the model version plus every member's
   instance data, merged with the members' stable IRIs, so what is published is what was
   checked.

The checkers are module B's (`ReleaseSources`); the engine is module D's (checks.md).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.release_checks import (
    MemberCheck,
    MemberCheckStatus,
    ReleaseChecks,
)
from dmw.data.knowledge.graphs.instance_assertions import named_triples
from dmw.data.knowledge.services.release_sources import written_against
from dmw.kernel.checks import CheckKind
from dmw.kernel.rdf import Quad, canonical_n_triples

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.services.release_sources import ReleaseSources
    from dmw.kernel.refs import CollectionVersionRef


async def check_release(
    sources: ReleaseSources,
    content_version: CollectionVersionRef,
    records: Sequence[ExtractionRecord],
    iris: KnowledgeIris,
) -> ReleaseChecks:
    """The release's check report. Every check runs, so a refusal names every member that
    failed, with the reasons the report's byte budget lists."""
    members: list[MemberCheck] = []
    merged: list[Quad] = []
    shapes_checks: tuple[str, ...] = ()
    for record in records:
        facts = record.facts
        instance_data = facts.instance_data
        if instance_data is None:
            members.append(
                MemberCheck(
                    extraction=str(facts.key),
                    written_against=written_against(facts),
                    status=MemberCheckStatus.NO_INSTANCE_DATA,
                    problems=(),
                )
            )
            continue
        graph = iris.extraction(facts.key)
        published = [
            Quad(subject, predicate, value, graph)
            for statement in named_triples(facts, iris)
            for subject, predicate, value in statement
        ]
        checked = await sources.check_instance_data(
            content_version,
            ["\n".join(statement.triples) for statement in instance_data.statements],
            canonical_n_triples(published),
        )
        if checked.shapes is not None and not shapes_checks:
            shapes_checks = tuple(
                result.check_id
                for result in checked.shapes.results
                if result.kind is CheckKind.SHAPES
            )
        members.append(
            MemberCheck(
                extraction=str(facts.key),
                written_against=written_against(facts),
                status=checked.status,
                problems=checked.problems,
            )
        )
        merged.extend(published)
    consistency = await sources.check_consistency(content_version, canonical_n_triples(merged))
    return ReleaseChecks.of(str(content_version), shapes_checks, tuple(members), consistency)
