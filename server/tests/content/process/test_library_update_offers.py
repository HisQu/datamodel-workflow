"""Spec (package follow-path; ADR-0037 Amendment 3: what a person changes is reviewed): a newer
library release withdraws the offers older releases left waiting, but never one a person has
committed to, also when the commit lands while the installation withdraws it
(`SystemChanges.withdraw` reads the head before its authors and scraps that head only). The DMW
library's updates and the upstream follow share this withdrawal. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import CheckedGraph, CreateItem, OntologyModuleContent
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.services.process.library_updates import LibraryUpdate
from dmw.kernel.ids import UserId
from tests.content.fictional_definitions import LABELS
from tests.content.process.test_library_update_basis import (
    INSTALLATION,
    TERMS,
    _keep_current,
    _pinning,
)
from tests.content.process.test_project_libraries import fictional_library, merged
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.ids import ChangeSetId, ProjectId

pytestmark = pytest.mark.asyncio

PERSON: Final = UserId.generate()
CURATOR_NOTE: Final = OntologyModuleContent(
    kind="ontology_module",
    name="Fictional curator's note",
    turtle=(
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "<https://example.invalid/fictional/notes#Ledger> a owl:Class .\n"
    ),
    graph=CheckedGraph.MODEL,
)


async def _waiting_offer(content: ContentModule) -> tuple[ProjectId, ProjectId, ChangeSetId]:
    """A project whose library offer waits for its curators."""
    library, _first, _step, _flow = await fictional_library(content)
    project = await _pinning(content, library)
    await merged(content, library, [CreateItem(TERMS), CreateItem(LABELS)])
    assert await _keep_current(content, project, library) is LibraryUpdate.WAITING
    offer = await content.library_updates.waiting_update(project, library)
    assert offer is not None
    return project, library, offer


async def _a_person_commits(content: ContentModule, offer: ChangeSetId) -> None:
    view = await content.project_change_sets.change_set_view(offer)
    await content.project_change_sets.commit_item_edits(
        offer,
        expected_head=view.diff.head,
        edits=[CreateItem(CURATOR_NOTE)],
        actor=PERSON,
        admit_pins=admit_any_pins,
    )


async def test_an_offer_a_person_committed_to_is_not_withdrawn_by_a_newer_release(
    content_module: ContentModule,
) -> None:
    project, library, offer = await _waiting_offer(content_module)
    await _a_person_commits(content_module, offer)
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])

    await _keep_current(content_module, project, library)

    assert (await content_module.change_sets.change_set(offer)).open_for_commits


async def test_a_commit_while_the_installation_withdraws_keeps_the_offer(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, library, offer = await _waiting_offer(content_module)
    await merged(content_module, library, [CreateItem(CURATOR_NOTE)])
    authors = ProjectChangeSetService.authors

    async def a_commit_lands_after(
        self: ProjectChangeSetService, change_set_id: ChangeSetId
    ) -> frozenset[UserId]:
        found = await authors(self, change_set_id)
        if change_set_id == offer and found == {INSTALLATION}:
            await _a_person_commits(content_module, offer)
        return found

    monkeypatch.setattr(ProjectChangeSetService, "authors", a_commit_lands_after)

    await _keep_current(content_module, project, library)

    assert (await content_module.change_sets.change_set(offer)).open_for_commits
