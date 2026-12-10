"""What a project offers once it saves a Workflow under a pinned library Workflow's name
(workflow-names design WN-3c, WN-5): one entry per name, the project's own in the library's
place, in the listing every list reads and in search, and only its current version. A
fictional library and project only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.public.services import PrepareIntent
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import merged
from tests.content.process.test_project_libraries import fictional_library, pinning_project

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio


async def _offered(
    content: ContentModule, version: CollectionVersionRef
) -> list[tuple[str, VersionRef]]:
    listing = await content.process_contracts.list_workflows(version, text_filter=None)
    return [(entry.name, entry.reference) for entry in listing.workflows]


async def _found(content: ContentModule, version: CollectionVersionRef) -> list[VersionRef]:
    found = await content.process_discovery.search(
        version, "Annotate", kinds=[ProjectItemKind.WORKFLOW]
    )
    return [item.item.reference for item in found]


async def test_the_projects_own_version_of_a_library_workflow_is_offered_in_its_place(
    content_module: ContentModule,
) -> None:
    """Spec: WN-3c, a new Workflow under a pinned library Workflow's name is the project's own
    version of it, recording that library version; WN-5, lists offer one entry per name and
    leave out a library Workflow whose name one of the project's own holds; earlier versions
    never appear. The Workflows page, start menus, pickers and chooser read `list_workflows`;
    search reads the discovery index."""
    library, library_version, _step, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, library_version)
    library_flow = await content_module.process_items.open_workflow(VersionRef.parse(flow))
    before = await content_module.project_content.latest_version(project)
    assert ("Annotate and model", VersionRef.parse(flow)) in await _offered(content_module, before)

    first = await merged(content_module, project, [CreateItem(library_flow)])
    own = VersionRef.parse(new_reference(first, ProjectItemKind.WORKFLOW, "Annotate and model"))
    saved = await content_module.process_items.open_workflow(own)
    assert saved.derived_from_workflows == (VersionRef.parse(flow),)
    changed_flow = library_flow.model_copy(update={"description": "The project's own, changed."})
    second = await merged(content_module, project, [CreateItem(changed_flow)])
    (changed,) = second.diff.items
    assert changed.item_id == own.item_id
    assert changed.new is not None

    version = await content_module.project_content.latest_version(project)
    offered = await _offered(content_module, version)
    assert [reference for name, reference in offered if name == "Annotate and model"] == [
        changed.new
    ]
    assert await _found(content_module, version) == [changed.new]


async def test_a_run_pinned_to_the_workflow_the_project_carries_on_still_prepares_it(
    content_module: ContentModule,
) -> None:
    """Spec: WN-4, "Runs: each keeps the exact version it started with"; WN-5 decides only what
    is offered. A Run started on the library's "Annotate and model" before the project saved its
    own version still names that exact version, which the project can still use (PG-5): asked
    for by reference, as a Run's next step asks (`start_values`, thread_control.py), it is
    prepared, not "not found"."""
    library, library_version, _step, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, library_version)
    library_flow = await content_module.process_items.open_workflow(VersionRef.parse(flow))
    await merged(content_module, project, [CreateItem(library_flow)])
    version = await content_module.project_content.latest_version(project)
    assert VersionRef.parse(flow) not in {
        reference for _, reference in await _offered(content_module, version)
    }

    prepared = await content_module.process_contracts.prepare(
        PrepareIntent(
            version=version,
            available=(),
            wanted_output=None,
            workflow=VersionRef.parse(flow),
            values={},
        )
    )

    assert [workflow.entry.reference for workflow in prepared.workflows] == [VersionRef.parse(flow)]


async def test_a_name_finds_the_workflow_a_save_under_it_continues_as_content_compares_names(
    content_module: ContentModule,
) -> None:
    """Spec: WN-1 and WN-4, the orchestrator's decision of 25 Nov on E3: the listing `named`
    gives the one Workflow offered under a name as Content compares names, case folded and runs
    of spaces as one ("STRASSE  lesen" is "Straße lesen"), so no client compares names itself;
    a library Workflow's name finds the library's, and a free name finds none."""
    library, library_version, _step, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, library_version)
    library_flow = await content_module.process_items.open_workflow(VersionRef.parse(flow))
    view = await merged(
        content_module,
        project,
        [CreateItem(library_flow.model_copy(update={"name": "Straße lesen"}))],
    )
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Straße lesen"))
    version = await content_module.project_content.latest_version(project)

    async def named(name: str) -> list[VersionRef]:
        listing = await content_module.process_contracts.list_workflows(
            version, text_filter=None, named=name
        )
        return [entry.reference for entry in listing.workflows]

    assert await named("STRASSE  lesen") == [own]
    assert await named("annotate AND model") == [VersionRef.parse(flow)]
    assert await named("Straßen lesen") == []


async def test_a_workflow_lists_every_more_general_workflow_it_is_a_kind_of_nearest_first(
    content_module: ContentModule,
) -> None:
    """Spec: ADR-0038 D2 and P-19, the hierarchy of items is the process graph's
    `rdfs:subClassOf`, across pinned libraries: a kind of a kind of a library Workflow lists
    both general Workflows, nearest first, each at the version the project sees; the general
    one lists none. Each item is also stated under its kind's class (F22), which is listed
    as no general Workflow, whichever statement comes first."""
    library, library_version, _step, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, library_version)
    library_flow = await content_module.process_items.open_workflow(VersionRef.parse(flow))

    async def kind_of(general: str, name: str) -> VersionRef:
        specific = library_flow.model_copy(update={"name": name, "kind_of": general})
        view = await merged(content_module, project, [CreateItem(specific)])
        return VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, name))

    places = await kind_of(flow, "Annotate places")
    await kind_of(str(places), "Annotate places in charters")
    version = await content_module.project_content.latest_version(project)
    listing = await content_module.process_contracts.list_workflows(version, text_filter=None)
    general_items = {
        entry.name: [(general.name, general.reference) for general in entry.general_items]
        for entry in listing.workflows
    }

    assert general_items["Annotate places in charters"] == [
        ("Annotate places", places),
        ("Annotate and model", VersionRef.parse(flow)),
    ]
    assert general_items["Annotate places"] == [("Annotate and model", VersionRef.parse(flow))]
    assert general_items["Annotate and model"] == []
