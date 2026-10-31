"""What readers of a definition's pins make of where it comes from (PK-12, Sol R3-2 to R3-4;
FR-WF-7): an item's `derived_from` and `kind_of` name its lineage, not what a run executes.
So a retired source doesn't stop the Workflow that runs its copy, a copy doesn't use the terms
its source's prompt used, and the process-ontology upgrade's currentness doesn't follow
lineage. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.public.process import PromptContent, StepContent
from dmw.content.public.project import (
    CreateItem,
    DeriveItem,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.services import RunScope
from dmw.content.upgrades.process_ontology_1.currentness import exact_pins
from dmw.kernel.ids import ProjectId
from tests.content.fictional_definitions import LABELS, annotation_step, new_reference
from tests.content.process.library_derivation_support import (
    by_kind,
    changed_step,
    library_with_root,
    merged,
    pinning_project,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule

PLACE: Final = "https://example.invalid/fictional#Place"
PLACES: Final = f"""@prefix owl: <http://www.w3.org/2002/07/owl#> .
<{PLACE}> a owl:Class .
"""


@pytest.mark.asyncio
async def test_a_retired_source_does_not_stop_the_workflow_that_runs_its_copy(
    content_module: ContentModule,
) -> None:
    """Spec: PG-6, FR-WF-7 (Sol R3-2): the library retires the step a project derived; the
    project's Workflow runs only the copy, which records the step as its source, so starting it
    is not refused for the retired step."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    view = await merged(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )
    (root,) = [
        new
        for _change, new in by_kind(view, ProjectItemKind.WORKFLOW)
        if (await content_module.process_items.open_workflow(new)).name == "Fictional root"
    ]
    current = library.step
    for state in (LifecycleState.DEPRECATED, LifecycleState.RETIRED):
        # PG-6: an active step is deprecated before it is retired.
        stored = await content_module.process_items.open_step(current)
        lifecycle = ItemLifecycle(state=state, reason="Fictional: superseded.", replaced_by="none")
        definition = stored.definition.model_copy(update={"lifecycle": lifecycle})
        view = await merged(
            content_module,
            library.project,
            [
                ReplaceItem(
                    current.item_id,
                    stored.model_copy(update={"definition": definition}),
                    based_on=current.version,
                )
            ],
        )
        (moved,) = (item.new for item in view.diff.items if item.item_id == current.item_id)
        assert moved is not None
        current = moved
    latest = await content_module.project_content.latest_version(project)

    states = await content_module.process_lifecycles.require_workflow_startable(
        root, latest, scope=RunScope.NEW_WORK
    )

    assert library.step not in {state.reference for state in states}


@pytest.mark.asyncio
async def test_a_copy_does_not_use_the_terms_its_sources_prompt_used(
    content_module: ContentModule,
) -> None:
    """Spec: reviews.md R-5, the items a term change reaches (Sol R3-4): a step copied from one
    whose prompt names a term, with a prompt of its own that doesn't, is not among the term's
    users; its source still is."""
    project = ProjectId.generate()
    view = await merged(
        content_module,
        project,
        [
            CreateItem(LABELS),
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Places", turtle=PLACES)),
            CreateItem(
                PromptContent(
                    kind="prompt",
                    name="Mark places",
                    text=f"Mark each {PLACE} with these labels:\n{{labels}}\n\n{{document}}\n",
                )
            ),
            CreateItem(
                PromptContent(
                    kind="prompt",
                    name="Mark names",
                    text="Mark each name with these labels:\n{labels}\n\n{document}\n",
                )
            ),
        ],
    )
    labels = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name).split("@", maxsplit=1)[0]
    places = new_reference(view, ProjectItemKind.PROMPT, "Mark places")
    names = new_reference(view, ProjectItemKind.PROMPT, "Mark names")
    view = await merged(content_module, project, [CreateItem(annotation_step(places, labels))])
    source = new_reference(view, ProjectItemKind.STEP, "Annotate entities")
    copy = annotation_step(names, labels)
    derived = StepContent.model_validate(
        {
            **copy.model_dump(mode="json"),
            "definition": {**copy.model_dump(mode="json")["definition"], "derived_from": [source]},
        }
    )
    view = await merged(content_module, project, [CreateItem(derived)])
    (copied,) = (item.new for item in view.diff.items if item.kind is ProjectItemKind.STEP)
    latest = await content_module.project_content.latest_version(project)

    details = await content_module.ontology.term_details(latest, PLACE)

    users = {str(usage.item.reference) for usage in details.usage}
    assert source in users
    assert str(copied) not in users


def test_currentness_follows_what_an_item_runs_not_where_it_comes_from() -> None:
    """Spec: V21, FR-WF-7 (Sol R3-3): the upgrade's currentness reads the versions an item
    runs; the version it was derived from and the general item it is a kind of are lineage,
    which the upgrade neither follows nor moves."""
    pinned = "019a1111-0000-7000-8000-000000000001@" + "1" * 40
    source = "019a1111-0000-7000-8000-000000000002@" + "2" * 40
    general = "019a1111-0000-7000-8000-000000000003@" + "3" * 40
    step = annotation_step(pinned, "019a1111-0000-7000-8000-000000000004")
    lineage = step.definition.model_copy(update={"derived_from": (source,), "kind_of": general})

    pins = exact_pins(step.model_copy(update={"definition": lineage}), core_types())

    assert pinned in pins
    assert source not in pins
    assert general not in pins
