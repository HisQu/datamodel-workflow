"""HTTP routes of project content (module B): corpora, references to exact versions, the
project's content and its ontology, its change sets, their reviews, and comments and
issues."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.content.change_sets.change_sets import change_sets_router
from dmw.api.routes.content.change_sets.corpus_change_sets import corpus_change_sets_router
from dmw.api.routes.content.change_sets.impact import impact_router
from dmw.api.routes.content.change_sets.question_imports import question_imports_router
from dmw.api.routes.content.change_sets.seed_sources import seed_sources_router
from dmw.api.routes.content.change_sets.workflow_saves import workflow_saves_router
from dmw.api.routes.content.content_reads import content_reads_router
from dmw.api.routes.content.corpora import corpora_router
from dmw.api.routes.content.git_host.checkpoints import checkpoints_router
from dmw.api.routes.content.git_host.connections import connections_router
from dmw.api.routes.content.git_host.hosting import hosting_router
from dmw.api.routes.content.git_host.source_imports import source_imports_router
from dmw.api.routes.content.process_terms import process_terms_router
from dmw.api.routes.content.project_content.ontology import ontology_router
from dmw.api.routes.content.project_content.process_contracts import process_contracts_router
from dmw.api.routes.content.project_content.process_graphs import process_graphs_router
from dmw.api.routes.content.project_content.project_content import project_content_router
from dmw.api.routes.content.project_content.work_boards import work_boards_router
from dmw.api.routes.content.references import references_router
from dmw.api.routes.content.reviews.curation import curation_router
from dmw.api.routes.content.reviews.discussions import discussions_router
from dmw.api.routes.content.reviews.history import history_router
from dmw.api.routes.content.reviews.problem_reports import problem_reports_router
from dmw.api.routes.content.reviews.review_collaboration import review_collaboration_router
from dmw.api.routes.content.reviews.reviews import reviews_router
from dmw.api.routes.content.reviews.upstream_imports import upstream_imports_router
from dmw.api.routes.content.versions.versions import versions_router

CONTENT_ROUTERS: Final = (
    corpora_router,
    references_router,
    project_content_router,
    change_sets_router,
    question_imports_router,
    corpus_change_sets_router,
    seed_sources_router,
    reviews_router,
    history_router,
    review_collaboration_router,
    curation_router,
    discussions_router,
    problem_reports_router,
    workflow_saves_router,
    hosting_router,
    checkpoints_router,
    connections_router,
    source_imports_router,
    impact_router,
    content_reads_router,
    ontology_router,
    upstream_imports_router,
    process_graphs_router,
    work_boards_router,
    versions_router,
    process_contracts_router,
    process_terms_router,
)

__all__ = ["CONTENT_ROUTERS"]
