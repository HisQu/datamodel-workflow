"""What the review's shapes would say about a process item draft, before it is saved
(reviews.md R-3, FR-MODEL-2: "shows the violation before review"; B6).

The editor's verdict reads the same shapes and the same rule as the review, not a copy: the
process graph a save would give, with the draft as the change context, checked with the
project's and its libraries' process shapes, and compared with the merged version the change
set would start from, as a merge compares a head with its base. Nothing is stored.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.process.graph.process_graph import GraphUse, change_context
from dmw.content.project.check_requests import (
    GraphChecks,
    checks_for,
    process_check_request,
    process_report,
)
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.project_repository import list_item_files
from dmw.content.reviews.shape_violations import NO_SHAPE_VIOLATIONS, shape_violations
from dmw.content.services.change_sets.check_runs import check_model_version, library_checks
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.content.services.process.process_graphs import module_curators, process_graph_at
from dmw.content.services.process.project_libraries import library_closure
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.reviews.shape_violations import ShapeViolations
    from dmw.content.services.context import ContentContext
    from dmw.kernel.checks import CheckRequest
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import GitObjectId


async def draft_shape_violations(
    context: ContentContext,
    *,
    project_id: ProjectId,
    version: CollectionVersionRef,
    base: GitObjectId,
    draft: ProcessItemVersion,
) -> ShapeViolations:
    """The shapes violations of `draft` saved on top of `version`, split against `base`, the
    merged version a change set from `version` is compared with. Only shapes run: the rest
    of the review's checks do not decide this."""
    curators = await module_curators(context, version, project_id)

    def build_request() -> tuple[CheckRequest, tuple[str, ...]]:
        store = context.open_store(version.collection_id)
        libraries = library_closure(context, version)
        checks = checks_for(store, version.commit, CheckedGraph.PROCESS) + library_checks(
            context, libraries, CheckedGraph.PROCESS
        )
        previous = next(
            (
                VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
                for item_file in list_item_files(store, version.commit)
                if item_file.location.item_id == draft.reference.item_id
            ),
            None,
        )
        request = process_check_request(
            GraphChecks(shapes_checks=checks.shapes_checks, competency_question_checks=()),
            model_closure(context, version, store).process_sources(),
            process_graph_at(
                context, version, project_id, curators, use=GraphUse.CHECKS, draft=draft
            ),
            change_context({draft.reference: previous}, version, context.instance_iris),
        )
        pins = tuple(str(library.version) for library in libraries)
        return replace(request, run_consistency_checks=False), pins

    request, pins = await in_worker_thread(build_request)
    if not request.shapes_checks:
        return NO_SHAPE_VIOLATIONS
    report = process_report(
        await context.check_results.run(
            context.check_engine,
            request,
            scope=(str(version), "draft", str(draft.reference), *pins, "process"),
        )
    )
    merged = await check_model_version(
        context, CollectionVersionRef(collection_id=version.collection_id, commit=base), project_id
    )
    return shape_violations(
        report.results, merged.process.results, same_item=context.instance_iris.without_versions
    )
