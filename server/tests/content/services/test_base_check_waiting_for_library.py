"""Spec (reviews.md R-3; M-4 and Johannes's O5, no dead end; the deploy rehearsal of 4 Dec):
a change set's base is checked to say what its head brought. A base whose pinned DMW library
core lacks a term this server writes waits for the library update, and this server cannot
check its process graph. The base is then checked without it, so the head's process findings
are compared with an empty base, and the update that brings the term is never refused for the
basis it replaces. The same holds for a project that holds an older core itself, as the DMW
library's project does before its load brings the release (the b266 rehearsal from live,
9 Dec). Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CheckedGraph, CreateItem, OntologyModuleContent
from dmw.content.services.change_sets.check_runs import base_check_run
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.kernel.ids import UserId
from tests.content.process.test_project_libraries import (
    fictional_library,
    merged,
    pinning_project,
)
from tests.seeding.test_library_basis import older_core_turtle

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import CollectionVersionRef


@pytest.mark.asyncio
async def test_a_base_waiting_for_its_library_update_is_checked_without_its_process_graph(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    older = OntologyModuleContent(
        kind="ontology_module",
        name="Fictional older DMW process ontology",
        turtle=older_core_turtle().decode(),
        graph=CheckedGraph.PROCESS,
    )
    with monkeypatch.context() as older_server:  # what an older server wrote
        older_server.setattr(
            "dmw.content.services.process.model_closure.missing_writer_terms",
            lambda _core: frozenset(),
        )
        library, _version, _step, _flow = await fictional_library(content_module)
        await merged(content_module, library, [CreateItem(older)])
        pinned = await content_module.project_content.latest_version(library)
        project, _labels = await pinning_project(content_module, library, pinned)
    base = await content_module.project_content.latest_version(project)
    context = content_module.model_closures._context  # noqa: SLF001 - the module's own context
    assert await in_worker_thread(
        lambda: model_closure(context, base).waits_for_library_update()
    ), "the fixture's base must wait for its library update"

    run = await base_check_run(
        context,
        change_set_id=await _change_set_on(content_module, base),
        base=base,
        project_id=project,
    )

    assert run.version == base
    assert run.process_report is None, "no process graph this server cannot check"


@pytest.mark.asyncio
async def test_a_base_holding_an_older_core_itself_is_checked_without_its_process_graph(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    older = OntologyModuleContent(
        kind="ontology_module",
        name="Fictional older DMW process ontology",
        turtle=older_core_turtle().decode(),
        graph=CheckedGraph.PROCESS,
    )
    with monkeypatch.context() as older_server:  # what an older server wrote
        older_server.setattr(
            "dmw.content.services.process.model_closure.missing_writer_terms",
            lambda _core: frozenset(),
        )
        project, _version, _step, _flow = await fictional_library(content_module)
        await merged(content_module, project, [CreateItem(older)])
    base = await content_module.project_content.latest_version(project)
    context = content_module.model_closures._context  # noqa: SLF001 - the module's own context
    closure = await in_worker_thread(lambda: model_closure(context, base))
    assert closure.core_is_older(), "the fixture's base must hold an older core"
    assert not closure.waits_for_library_update(), "its own core, not a pinned library's"

    run = await base_check_run(
        context,
        change_set_id=await _change_set_on(content_module, base),
        base=base,
        project_id=project,
    )

    assert run.version == base
    assert run.process_report is None, "no process graph this server cannot check"


async def _change_set_on(content: ContentModule, base: CollectionVersionRef) -> ChangeSetId:
    """A change set the base run is stored on: the check store keeps runs of open ones only."""
    record = await content.change_sets.open_change_set(
        collection_id=base.collection_id, title="Fictional.", actor=UserId.generate()
    )
    return record.change_set_id
