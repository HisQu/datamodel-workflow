"""Adapter from project content (module B) to the port knowledge data (module D) declares
for a release's model and source graphs (knowledge-data.md K-10) and its checks (D4), so D
imports nothing of B (architecture §4.3). The checks are B's own instance-data checker, the
one every submission passes, for a release and before an acceptance alike: no second
checker."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.project import BlankNode, RdfLiteral, RdfTriple
from dmw.data import (
    InstanceDataCheck,
    MemberProblem,
    ModelModule,
    SourceDocument,
    SourceSegment,
)
from dmw.kernel import rdf

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content import ContentModule
    from dmw.content.public.corpus import Segment
    from dmw.kernel.checks import CheckReport, ClaimKind, DerivedGraph, ReasoningProfile
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

_LANGUAGE_STRING = "http://www.w3.org/1999/02/22-rdf-syntax-ns#langString"
_STRING = "http://www.w3.org/2001/XMLSchema#string"


@final
class ContentReleaseSources:
    """`ReleaseSources` over the ontology, corpus, project content and instance-data
    services."""

    __slots__ = ("_content",)

    def __init__(self, content: ContentModule) -> None:
        self._content = content

    async def latest_content_version(self, project_id: ProjectId) -> CollectionVersionRef:
        return await self._content.project_content.latest_version(project_id)

    async def merged_content_version(
        self, project_id: ProjectId, commit: GitObjectId
    ) -> CollectionVersionRef:
        return await self._content.project_content.merged_version(project_id, commit)

    async def check_terms(
        self, content_version: CollectionVersionRef, statements: Sequence[str]
    ) -> tuple[MemberProblem, ...]:
        checked = await self._content.instance_data.check_terms(
            content_version, prefixes="", statements=statements
        )
        return tuple(
            MemberProblem(statement=problem.index, reason=problem.reason)
            for problem in checked.problems
        )

    async def check_published(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        return await self._content.instance_data.check_published(content_version, graph)

    async def derived(self, content_version: CollectionVersionRef, graph: bytes) -> DerivedGraph:
        (derived,) = await self._content.instance_data.derived(content_version, (graph,))
        return derived

    async def check_instance_data(
        self,
        content_version: CollectionVersionRef,
        statements: Sequence[str],
        *,
        claims: Sequence[ClaimKind],
        reasoning_profile: ReasoningProfile | None,
    ) -> InstanceDataCheck:
        checked = await self._content.instance_data.check(
            content_version,
            prefixes="",
            statements=statements,
            claims=claims,
            reasoning_profile=reasoning_profile,
        )
        return InstanceDataCheck(
            status=checked.status,
            problems=tuple(
                MemberProblem(statement=problem.index, reason=problem.reason)
                for problem in checked.problems
            ),
            report=checked.report,
        )

    async def model_modules(
        self,
        content_version: CollectionVersionRef,
        *,
        blank_node: Callable[[VersionRef, str], rdf.Iri],
    ) -> Sequence[ModelModule]:
        """Every module a release carries, so a pinned one changed in DMW under a licence
        that forbids sharing derivatives refuses the release (`require_shareable`)."""
        model = await self._content.ontology.model_graph(content_version)
        await self._content.term_alignments.require_shareable(
            content_version, [module.reference.item_id for module in model.modules]
        )
        return [
            ModelModule(
                reference=module.reference,
                triples=tuple(
                    _triple(triple, module.reference, blank_node)
                    for triple in module.graph.sorted_triples()
                ),
            )
            for module in model.modules
        ]

    async def source_document(self, reference: VersionRef) -> SourceDocument:
        opened = await self._content.corpora.open_document(reference)
        document = opened.document
        segments: list[SourceSegment] = []

        def walk(segment: Segment, path: str) -> None:
            segments.append(
                SourceSegment(
                    path=path,
                    segment_type=segment.segment_type,
                    ordinal=segment.ordinal,
                    start=segment.start,
                    end=segment.end,
                )
            )
            for child in segment.children:
                walk(child, f"{path}/{child.step}" if path else str(child.step))

        walk(document.root_segment, "")
        return SourceDocument(
            reference=reference, key=document.key, text=document.text, segments=tuple(segments)
        )


def _triple(
    triple: RdfTriple, reference: VersionRef, blank_node: Callable[[VersionRef, str], rdf.Iri]
) -> tuple[rdf.Iri, rdf.Iri, rdf.Term]:
    def named(term: object) -> rdf.Iri:
        if isinstance(term, BlankNode):
            return blank_node(reference, term.label)
        return rdf.Iri(str(getattr(term, "value", "")))

    value = triple.object
    if isinstance(value, RdfLiteral):
        if value.language is not None:
            term: rdf.Term = rdf.Literal(value.lexical_form, None, value.language)
        elif value.datatype.value == _STRING:
            term = rdf.Literal(value.lexical_form)
        else:
            term = rdf.Literal(value.lexical_form, rdf.Iri(value.datatype.value))
    else:
        term = named(value)
    return named(triple.subject), rdf.Iri(triple.predicate.value), term
