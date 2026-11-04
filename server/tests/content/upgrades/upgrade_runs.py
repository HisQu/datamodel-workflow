"""The process ontology upgrade's end-to-end test steps over the real application: projects
with content as a release 2 server stored it, installation runs, merges and reads.
Fictional projects and items only."""

from __future__ import annotations

from contextlib import contextmanager
from functools import partial
from typing import TYPE_CHECKING

from dmw.api.dmw_library import installation_standing
from dmw.content.upgrades.process_ontology_1.currentness import needs_next_version
from dmw.kernel.ids import ProjectId, UserId
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.api.resources import ApplicationResources
    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.public.services import PinAdmission
    from dmw.content.services.reviews.system_changes import StandingOf
    from dmw.content.upgrades.process_ontology_1.preflight import ProjectPreflight
    from dmw.content.upgrades.process_ontology_1.upgrade import ProcessOntologyUpgrade
    from dmw.kernel.refs import GitObjectId
    from dmw.seeding import DmwApiClient


async def admit(_libraries: frozenset[ProjectId]) -> None:
    """Every pin is admitted: these fictional projects pin no library."""


async def admit_every_pin(_project: ProjectId) -> PinAdmission:
    return admit


def upgrade_of(client: TestClient) -> ProcessOntologyUpgrade:
    resources: ApplicationResources = client.app_state["application_resources"]
    return resources.content.process_ontology


@contextmanager
def stored_by_a_release_2_server(client: TestClient) -> Iterator[None]:
    """Merges as a release 2 server made them: without this server's hold, which would
    refuse them, since content in release 2's terms is not current."""
    resources: ApplicationResources = client.app_state["application_resources"]

    async def admit_every_merge(
        _record: ChangeSetRecord, _head: GitObjectId, _target_head: GitObjectId | None
    ) -> None:
        return None

    admitted = resources.content.change_sets.admit_merges_with(admit_every_merge)
    try:
        yield
    finally:
        resources.content.change_sets.admit_merges_with(admitted)


def runs(client: TestClient, project_id: str, actor: str) -> dict[ProjectId, ProjectPreflight]:
    """An installation run over the project, as the installation: the state of each project
    it moved or found current or held; one it could not move is absent."""
    assert client.portal is not None
    return client.portal.call(
        partial(
            upgrade_of(client).upgrade_installation,
            [ProjectId.parse(project_id)],
            actor=UserId.parse(actor),
            admission=admit_every_pin,
            standing=installation_standing_of(client),
        )
    )


def installation_standing_of(client: TestClient) -> StandingOf:
    """The installation's standing as `upgrade_every_project` gives it. No fictional project
    here is the DMW library's, so each project's rules decide."""
    resources: ApplicationResources = client.app_state["application_resources"]
    return partial(installation_standing, resources.accounts, ProjectId.generate())


def run(client: TestClient, project_id: str, actor: str) -> ProjectPreflight:
    return runs(client, project_id, actor)[ProjectId.parse(project_id)]


def merged_change_set(
    api: DmwApiClient, project_id: str, title: str, edits: list[JsonValue]
) -> str:
    proposed = api.propose_change_set(project_id, title, edits)
    return merge_loader_change_set(api, proposed.change_set.change_set_id, title)


def new_project(api: DmwApiClient, name: str) -> str:
    """A new project; its creator curates every kind."""
    return api.create_project(name).id


def stale_items(api: DmwApiClient, project_id: str, version: str) -> list[str]:
    """The items at a version (`<collection>@<commit>`, or a commit) that need a next one."""
    codec = item_file_codec()
    return [
        entry.item_id
        for entry in api.items(project_id, version.rsplit("@", 1)[-1])
        if needs_next_version(api.item_file(entry.reference), codec)
    ]


def latest_of(api: DmwApiClient, project_id: str) -> str:
    return api.project_content(project_id).latest_version
