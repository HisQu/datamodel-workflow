"""Run the checks of a whole model version at one commit of a change set (D-13), and store
the report as a check run for that commit; or check a merged model version on request, as a
change set's base is checked, for the status of the version the Data model page shows
(FR-MODEL-4, design pass section 9), with its process graph's checks beside them.

The model's request holds the project's own model checks and every pinned library's, and
the context graphs of checks.md TA-2: the bound reference vocabularies, and for a change
set the terms it adds. A change set that touches a process item, or a shapes item or
question that might check the process graph, also gets the second request on the process
graph (process-governance.md PG-3) if the project or a library it pins has any process
checks: a library's shapes and questions check every project that pins it (PG-5). Its
report joins the same check run.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.content.domain.project_items import PROCESS_GRAPH_NOT_CHECKED, CheckRun, CheckRunId
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.process_graph import GraphUse, change_context
from dmw.content.project.check_requests import (
    GraphChecks,
    check_key,
    check_request_for,
    checks_for,
    process_check_request,
    process_report,
)
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.content.reviews.shape_violations import compares_with_base
from dmw.content.services.change_sets.head_checks import store_while_open
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.content.services.process.process_graphs import module_curators, process_graph_at
from dmw.content.services.process.project_libraries import library_closure
from dmw.content.services.project.term_alignments import model_context_graphs
from dmw.content.services.project.upstream_pins import pinned_repositories
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import LibraryVersion
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.checks import CheckReport, CheckRequest, CheckResult
    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId
    from dmw.kernel.refs import GitObjectId

PROCESS_CHECK_TRIGGERS: Final = PROCESS_ITEM_KINDS | {
    ProjectItemKind.SHAPES,
    ProjectItemKind.COMPETENCY_QUESTION,
}
"""Touching one of these kinds runs the process checks; so does an ontology module that extends
the process ontology (`touches_process_checks`)."""


class ProcessChecks(StrEnum):
    """Which process checks a proposal's run holds. Any but the default is only for the
    installation's load of the library it ships (ADR-0037, amendment 4)."""

    AS_TOUCHED = "as_touched"
    """The process graph is checked if the change touches it (`touches_process_checks`), or if
    an earlier run of the head has a process report: checked again, a head is checked no less."""
    OMITTED = "omitted"
    """It is not, and a run whose change touches it says so (`PROCESS_GRAPH_NOT_CHECKED`)."""
    ALWAYS = "always"
    """It is checked whatever the change touches."""


@dataclass(frozen=True, slots=True)
class VersionChecks:
    """The checks of one merged version: the model's, and its process graph's."""

    model: CheckReport
    process: CheckReport

    @property
    def may_run_again(self) -> bool:
        """Whether the engine stopped a check, so running them again may get further: the
        Data model page then offers "Check this version" (checks.md, reuse of a report)."""
        return _stopped_by_engine((*self.model.results, *self.process.results))


def _stopped_by_engine(results: Iterable[CheckResult]) -> bool:
    """Whether the engine stopped a check (`CannotRunReason.is_transient`): a fresh run of
    the same checks may get further. B's own reports: a stored base run is checked again,
    and a version's page offers to run them again."""
    return any(
        result.cannot_run_reason is not None and result.cannot_run_reason.is_transient
        for result in results
    )


@dataclass(frozen=True, slots=True)
class ChangeScope:
    """What the checks of a change set's head need beyond the head: its project, the base
    it is compared with, and the items it touches."""

    project_id: ProjectId
    base: GitObjectId
    touched: Sequence[ItemLocation]


async def run_checks_at(  # noqa: PLR0913 - keyword-only facts of one check run
    context: ContentContext,
    *,
    change_set_id: ChangeSetId,
    collection_id: CollectionId,
    commit: GitObjectId,
    change: ChangeScope | None,
    process_checks: ProcessChecks = ProcessChecks.AS_TOUCHED,
    view: bool = False,
) -> CheckRun:
    """`change` is `None` where only the model's checks matter (a base the conflict check
    compares with, `base_check_run`): no change context, no process checks. `view`: a page's
    own look, which may read a kept report that met the time limit (`CheckResultCache.run`)."""
    version = CollectionVersionRef(collection_id=collection_id, commit=commit)
    if change is not None and process_checks is ProcessChecks.AS_TOUCHED:
        earlier = await context.records.check_runs.latest_for(change_set_id, commit)
        if earlier is not None and earlier.process_report is not None:
            process_checks = ProcessChecks.ALWAYS
    concerns_process = change is not None and (
        process_checks is ProcessChecks.ALWAYS
        or await in_worker_thread(
            lambda: touches_process_checks(context.open_store(collection_id), commit, change)
        )
    )
    omitted = concerns_process and process_checks is ProcessChecks.OMITTED
    wants_process_checks = concerns_process and not omitted
    curators = (
        await module_curators(context, version, change.project_id)
        if change is not None and wants_process_checks
        else {}
    )

    def build_requests() -> tuple[CheckRequest, CheckRequest | None]:
        store = context.open_store(collection_id)
        model_request, libraries = _model_request(
            context, store, version, None if change is None else change.base
        )
        if change is None or not wants_process_checks:
            return model_request, None
        # Even with no shapes or questions, a touched process graph gets its consistency
        # checks (F72): the request is built whatever the optional checks hold (BA11-02).
        checks = checks_for(store, commit, CheckedGraph.PROCESS) + library_checks(
            context, libraries, CheckedGraph.PROCESS
        )
        touched_ids = {item.item_id for item in change.touched}
        at_base = {
            item_file.location.item_id: VersionRef(
                item_id=item_file.location.item_id, version=item_file.file.blob
            )
            for item_file in list_item_files(store, change.base)
            if item_file.location.item_id in touched_ids
        }
        at_head = [
            VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
            for item_file in list_item_files(store, commit)
            if item_file.location.item_id in touched_ids
        ]
        touched_versions = {reference: at_base.get(reference.item_id) for reference in at_head}
        graph = process_graph_at(context, version, change.project_id, curators, use=GraphUse.CHECKS)
        context_graph = change_context(touched_versions, version, context.instance_iris)
        model = model_closure(context, version, store).process_sources()
        return model_request, process_check_request(checks, model, graph, context_graph)

    model_request, process_request = await in_worker_thread(build_requests)
    report = await context.check_results.run(context.check_engine, model_request, view=view)
    process = (
        process_report(
            await context.check_results.run(context.check_engine, process_request, view=view)
        )
        if process_request is not None
        else (PROCESS_GRAPH_NOT_CHECKED if omitted else None)
    )
    run = CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=change_set_id,
        version=version,
        ran_at=context.now(),
        report=report,
        process_report=process,
    )
    await store_while_open(context, change_set_id, partial(context.records.check_runs.insert, run))
    return run


def touches_process_checks(store: VersionStore, head: GitObjectId, change: ChangeScope) -> bool:
    """Whether the change touches what the process checks read: a kind of
    PROCESS_CHECK_TRIGGERS, an ontology module that extends the process ontology, or test data
    a process question is asked over (X-05), at its head or its base (PG-3). A domain module or
    an example alone does not: its edits never reach the process graph."""
    if any(item.kind in PROCESS_CHECK_TRIGGERS for item in change.touched):
        return True
    modules = {
        item.item_id for item in change.touched if item.kind is ProjectItemKind.ONTOLOGY_MODULE
    }
    examples = {
        item.item_id for item in change.touched if item.kind is ProjectItemKind.FEW_SHOT_EXAMPLE
    }
    versions = (head, change.base)
    return (
        bool(modules)
        and any(
            read_rdf_item_header(required_blob(store, item_file.file.blob)).graph
            is CheckedGraph.PROCESS
            for version in versions
            for item_file in list_item_files(store, version)
            if item_file.location.item_id in modules
        )
    ) or (
        bool(examples)
        and any(
            check_key(test_data.check_id) in examples
            for version in versions
            for test_data in checks_for(store, version, CheckedGraph.PROCESS).test_data_checks
        )
    )


async def base_check_run(
    context: ContentContext,
    *,
    change_set_id: ChangeSetId,
    base: CollectionVersionRef,
    project_id: ProjectId | None,
) -> CheckRun:
    """The checks of a change set's base, stored once as a check run of the change set at the
    base commit: what its head is compared with (reviews.md R-3, R-5). The model's, as
    `run_checks_at` checks a base; with `project_id` also the process graph's without a
    change context, as a merged version is checked. A stored run without the process report
    is checked again when it is asked for, and so is one a check of which stopped for a
    reason that may pass (`CannotRunReason.is_transient`). A base whose core is older than
    this server (`core_is_older`, M-4) has no process graph this server can check: one that
    waits for the DMW library update the change brings, or a library's own core before its
    load brings it to the release. The head's process findings are then compared with the
    process report of a run stored for the base before, or else with an empty base, as for a
    base run without the process report (`merge_blocks`). A head whose own core is older has
    no process report from this server, so it never gets here; a run an older server stored
    for a head is not checked again."""
    if project_id is not None and await in_worker_thread(
        lambda: model_closure(context, base, context.open_store(base.collection_id)).core_is_older()
    ):
        project_id = None
    stored = await context.records.check_runs.latest_for(change_set_id, base.commit)
    if (
        stored is not None
        and (project_id is None or stored.process_report is not None)
        and not _stopped_by_engine(stored.results)
    ):
        return stored
    if project_id is None:
        return await run_checks_at(
            context,
            change_set_id=change_set_id,
            collection_id=base.collection_id,
            commit=base.commit,
            change=None,
        )
    checks = await check_model_version(context, base, project_id)
    run = CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=change_set_id,
        version=base,
        ran_at=context.now(),
        report=checks.model,
        process_report=checks.process,
    )
    await store_while_open(context, change_set_id, partial(context.records.check_runs.insert, run))
    return run


async def compared_base_check_run(
    context: ContentContext,
    *,
    head_run: CheckRun,
    base: CollectionVersionRef,
    project_id: ProjectId,
) -> CheckRun | None:
    """The base's checks a head with shapes violations or failing test data is compared
    with (reviews.md R-3), with the process graph's where the head's process checks found
    one; `None` if the head has none. Asked for when the review or a merge needs it, not
    after every check run: most heads are never merged as they are. The conflict check
    reads the same run (R-5)."""
    if not compares_with_base(head_run.results):
        return None
    process = head_run.process_report
    return await base_check_run(
        context,
        change_set_id=head_run.change_set_id,
        base=base,
        project_id=(
            project_id if process is not None and compares_with_base(process.results) else None
        ),
    )


async def check_model_version(
    context: ContentContext,
    version: CollectionVersionRef,
    project_id: ProjectId,
    *,
    view: bool = False,
) -> VersionChecks:
    """The checks of one merged version without a change: the model's, as `run_checks_at`
    checks a base, sharing that run's cached report; and the process graph's, with no change
    context, the project's and its libraries' process checks after the consistency checks
    (F72). Nothing is stored, since a version never changes. A version whose model
    request equals an earlier one, such as the merge of a change set's checked head that adds
    no term to align (`model_context_graphs`), reads that report while `CheckResultCache`
    keeps it; the process graph's names its version in its change context, so it runs for each.
    `view`: as `run_checks_at`'s."""
    curators = await module_curators(context, version, project_id)

    def build_requests() -> tuple[CheckRequest, CheckRequest]:
        store = context.open_store(version.collection_id)
        request, libraries = _model_request(context, store, version, None)
        checks = checks_for(store, version.commit, CheckedGraph.PROCESS) + library_checks(
            context, libraries, CheckedGraph.PROCESS
        )
        process = process_check_request(
            checks,
            model_closure(context, version, store).process_sources(),
            process_graph_at(context, version, project_id, curators, use=GraphUse.CHECKS),
            change_context({}, version, context.instance_iris),
        )
        return request, process

    request, process = await in_worker_thread(build_requests)
    return VersionChecks(
        model=await context.check_results.run(context.check_engine, request, view=view),
        process=process_report(
            await context.check_results.run(context.check_engine, process, view=view)
        ),
    )


def _model_request(
    context: ContentContext,
    store: VersionStore,
    version: CollectionVersionRef,
    base: GitObjectId | None,
) -> tuple[CheckRequest, Sequence[LibraryVersion]]:
    """The model's request at `version`, with its pinned libraries' model checks and the
    context graphs; `base` adds the terms a change set adds since it."""
    libraries = library_closure(context, version)
    request = check_request_for(
        store,
        version.commit,
        library_checks=library_checks(context, libraries, CheckedGraph.MODEL),
        context_graphs=model_context_graphs(context, version, base),
        shipped_terms_vocabulary=not model_closure(
            context, version, store
        ).develops_terms_vocabulary,
        repositories=pinned_repositories(context, version),
    )
    return request, libraries


def library_checks(
    context: ContentContext, libraries: Sequence[LibraryVersion], graph: CheckedGraph
) -> GraphChecks:
    """Every pinned library's checks of `graph`, nearest library first (PG-5)."""
    checks = GraphChecks(shapes_checks=(), competency_question_checks=())
    for library in libraries:
        library_store = context.open_store(library.version.collection_id)
        checks = checks + checks_for(library_store, library.version.commit, graph)
    return checks
