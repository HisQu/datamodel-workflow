"""Compose bounded request tools solely from frozen run data and scoped corpus access."""

from __future__ import annotations

import json
from gta.completion import Message, estimate_tokens
from collections.abc import Container
from dataclasses import dataclass, field
from pydantic import TypeAdapter
from datamodel_workflow.knowledge.selection import FrozenOntology, frozen_ontology
from datamodel_workflow.rdf.graphs import RdfInput
from .bounded_execution import run_bounded

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from datamodel_workflow.generation.execution import ToolRuntime
from datamodel_workflow.generation.request_tools import RequestToolContext
from datamodel_workflow.generation.search import (
    SearchHit,
    SearchReceipt,
    SearchSession,
    parse_corpus_search_transcript,
)
from datamodel_workflow.knowledge.loading import knowledge_from_frozen_inputs
from datamodel_workflow.corpus.sources import merge_evidence_sources
from datamodel_workflow.steps.kinds.context import (
    GuidelinesContext,
    ExamplesContext,
    OntologyContext,
    SourcesContext,
)
from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun, PreparedStep
from .inputs import CurrentCorpusAccess, source_document


def _tool_sources(
    prepared: PreparedRun, step: PreparedStep
) -> tuple[SourceDocument, ...]:
    """Tools cite only the frozen run sources and declared materials."""
    if "sources" in step.context:
        source_context = SourcesContext.model_validate_json(
            json.dumps(step.context["sources"])
        )
        sources = merge_evidence_sources(
            source_context.documents, source_context.materials
        )
    else:
        sources = prepared.documents
    material = step.context.get("materials")
    if isinstance(material, dict):
        sources = merge_evidence_sources(
            sources,
            TypeAdapter(tuple[SourceDocument, ...]).validate_python(
                material.get("documents", [])
            ),
        )
    return sources


def _shapes_by_term(
    ontology: OntologyContext, terms: Container[str]
) -> dict[str, set[str]]:
    shapes: dict[str, set[str]] = {}
    graph = run_bounded(
        frozen_ontology,
        (ontology.shape_modules, ontology.base.policy.max_triples),
        seconds=ontology.base.policy.max_seconds,
        label="request shape lookup",
    )
    for triple in graph.triples:
        line = " ".join(triple) + " ."
        for term in triple:
            if term.startswith("<") and term[1:-1] in terms:
                shapes.setdefault(term[1:-1], set()).add(line)
    return shapes


@dataclass
class PipelineTools:
    access: CurrentCorpusAccess
    branch: str
    discovered: tuple[DocumentRef, ...] = ()
    sessions: dict[str, SearchSession] = field(default_factory=dict)
    axiom_indexes: dict[
        tuple[tuple[RdfInput, ...], tuple[tuple[str, str], ...], int], FrozenOntology
    ] = field(default_factory=dict)

    def _axioms(
        self, ontology: OntologyContext, manifest: SnapshotManifest
    ) -> FrozenOntology:
        bases = tuple(
            (module.tbox.path, module.ontology_iri) for module in manifest.modules
        )
        key = (ontology.base.modules, bases, ontology.base.policy.max_triples)
        if key not in self.axiom_indexes:
            self.axiom_indexes[key] = run_bounded(
                frozen_ontology,
                (ontology.base.modules, ontology.base.policy.max_triples),
                seconds=ontology.base.policy.max_seconds,
                label="request ontology lookup",
                kwargs={"bases": dict(bases)},
            )
        return self.axiom_indexes[key]

    def _discovered(self, references: tuple[DocumentRef, ...]) -> None:
        self.discovered = tuple(dict.fromkeys((*self.discovered, *references)))

    def restore(
        self, prepared: PreparedRun, checkpoints: tuple[Checkpoint, ...]
    ) -> None:
        """Rebuild search evidence and aggregate bounds from recorded exchanges."""
        by_id = {step.id: step for step in prepared.steps}
        for checkpoint in checkpoints:
            step = by_id[checkpoint.step_id]
            if "corpus_search" not in step.tools or not checkpoint.turns:
                continue
            tools = self(prepared, step)
            assert tools is not None
            turn = checkpoint.turns[-1]
            transcript = turn.messages + (
                (turn.assistant_message,) if turn.assistant_message is not None else ()
            )
            parse_corpus_search_transcript(transcript, session=tools.search_session)

    def __call__(self, prepared: PreparedRun, step: PreparedStep) -> ToolRuntime | None:
        if not step.tools:
            return None
        guidelines = (
            GuidelinesContext.model_validate_json(
                json.dumps(step.context["guidelines"])
            )
            if "guidelines" in step.context
            else None
        )
        if set(step.tools) <= {"guideline_lookup"}:
            return ToolRuntime(
                RequestToolContext(
                    project_id=prepared.scope.project_id,
                    branch=self.branch,
                    snapshot_sha256=prepared.snapshot.closure_sha256,
                    index=None,
                    enabled_tools=step.tools,
                    guidelines=guidelines,
                ),
                limits=prepared.limits,
            )
        ontology = OntologyContext.model_validate_json(
            json.dumps(step.context.get("ontology"))
        )
        if (
            ontology.knowledge_config is None
            or ontology.base.manifest_json is None
            or ontology.tool_context_budget is None
        ):
            raise InvalidRequest(
                "Request tools need frozen knowledge configuration and manifest",
                code="pipeline.tool_knowledge",
            )
        manifest = SnapshotManifest.model_validate_json(ontology.base.manifest_json)
        knowledge = knowledge_from_frozen_inputs(
            manifest,
            ontology.base.modules,
            ontology.knowledge_config,
            token_budget=ontology.tool_context_budget,
            token_counter=lambda text: (
                estimate_tokens((Message(role="user", content=text),)).tokens
            ),
        )
        sources = _tool_sources(prepared, step)
        groups = (
            ExamplesContext.model_validate_json(
                json.dumps(step.context["examples"])
            ).groups
            if "examples" in step.context
            else ()
        )
        aliases = {
            document: tuple(
                source.source_id
                for source in sources
                if source.document.document_id == document
            )
            for document in {source.document.document_id for source in sources}
        }
        cqs = {
            iri: tuple(
                cq for cq in ontology.base.cqs if cq.query and f"<{iri}>" in cq.query
            )
            for iri in knowledge.index.terms
        }
        shapes = (
            _shapes_by_term(ontology, knowledge.index.terms)
            if "term_contracts" in step.tools
            else {}
        )
        axioms = (
            self._axioms(ontology, manifest) if "term_axioms" in step.tools else None
        )
        context = RequestToolContext(
            project_id=prepared.scope.project_id,
            branch=self.branch,
            snapshot_sha256=prepared.snapshot.closure_sha256,
            index=knowledge.index,
            enabled_tools=step.tools,
            ontology=axioms,
            guidelines=guidelines,
            sources=sources,
            example_groups=groups,
            resolved_references={
                alias: ids[0] for alias, ids in aliases.items() if len(ids) == 1
            },
            cqs_by_term={iri: values for iri, values in cqs.items() if values},
            shapes_by_term={
                iri: tuple(sorted(values)) for iri, values in shapes.items()
            },
        )
        policy = ontology.corpus_search_policy
        session = None
        search = None
        if "corpus_search" in step.tools:
            if (
                policy is None
                or not sources
                or len({source.document.corpus_id for source in sources}) != 1
            ):
                raise InvalidRequest(
                    "Corpus search needs frozen policy and one scoped corpus",
                    code="pipeline.tool_search_scope",
                )
            corpus_id = sources[0].document.corpus_id
            if (prepared.scope.project_id, corpus_id) != (
                self.access.installed.project_id,
                self.access.installed.corpus_id,
            ):
                raise InvalidRequest(
                    "Corpus search differs from installed corpus",
                    code="pipeline.tool_search_scope",
                )
            session = self.sessions.setdefault(
                prepared.run_id,
                SearchSession(
                    policy=policy,
                    project_id=prepared.scope.project_id,
                    corpus_id=corpus_id,
                    prepared_sources=sources,
                    on_discovered=self._discovered,
                ),
            )
            if session.policy != policy:
                raise InvalidRequest(
                    "Corpus search policy changed within a run",
                    code="pipeline.tool_search_policy",
                )

            async def search(query: str, limit: int) -> SearchReceipt:
                page = await self.access.search_current(
                    prepared.scope.owner_id, query, limit=limit, policy=policy
                )
                return SearchReceipt(
                    project_id=prepared.scope.project_id,
                    corpus_id=corpus_id,
                    query=query,
                    normalized_query=policy.normalized_query(query),
                    limit=limit,
                    visibility_version=page.visibility_version,
                    candidate_count=page.candidate_count,
                    candidate_cap=page.candidate_cap,
                    incomplete=page.incomplete,
                    omission_reasons=page.omission_reasons,
                    hits=tuple(
                        SearchHit(
                            source=source_document(
                                hit.source.document, hit.source.sections
                            ),
                            score=hit.score,
                        )
                        for hit in page.hits
                    ),
                )

        return ToolRuntime(
            context,
            search_session=session,
            corpus_search=search,
            limits=prepared.limits,
        )
