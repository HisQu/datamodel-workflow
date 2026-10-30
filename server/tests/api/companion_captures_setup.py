"""Fictional HTTP capture world; reuse the extraction connector and Graph Store fixtures."""

from __future__ import annotations

import hashlib
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient

from dmw.accounts import CompanionAppId, Principal
from dmw.api.application import create_app
from dmw.api.companion_proposals import CompanionProposals
from dmw.api.resources import ApplicationResources
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import (
    CreateItem,
    PatchRdfItem,
    ProcessItemVersion,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.data import CurationDecisionKind, ExtractionRecord, ItemVersionIri, ResultKey
from dmw.kernel.config import CompanionAppDataSettings
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.seeding import DmwApiClient
from tests.accounts.support import FAST_HASHING_CONFIGURATION
from tests.accounts.test_companion_identity import FakeEngine
from tests.api.library_extraction import connected_connector, extractions, library_thread, prepare
from tests.api.routes.data.knowledge_world import member as _member
from tests.api.routes.data.test_instance_data_routes import IRI_BASE, _ok, _statement
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import SERVER_ORIGIN, accept_turn, message, receive_until
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.data.knowledge.companion_admissions.support import capture, replace_value
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import admit_any_pins, at, clear_dmw_environment, unused_local_port
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.accounts import CompanionActorLink
    from dmw.content.public.project import ChangeSetView
    from dmw.data import Admission, CompanionCapture, CompanionProposal
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.refs import VersionRef
    from tests.api.threads_setup import ApiWorld
    from tests.stored_state import StoredState

APP: Final = CompanionAppId("researchspace")
TOKEN: Final = "fictional-service-token"  # noqa: S105 - fictional
TOKEN_DIGEST: Final = hashlib.sha256(TOKEN.encode()).hexdigest()
ISSUER: Final = "https://auth.example.invalid"
TARGET: Final = "companion-test"
NAME: Final = f"{FICTIONAL_NAMESPACE}name"


@dataclass(frozen=True)
class Historian:
    user_id: str
    link: CompanionActorLink


@dataclass(frozen=True, slots=True)
class Released:
    """The capture world released, before its export: its result, and who may save."""

    base: dict[str, JsonValue]
    dataset_id: str
    historians: tuple[Historian, Historian]
    outsider: Historian
    app_settings: CompanionAppDataSettings


@dataclass(frozen=True, slots=True)
class StoppedServer:
    """A capture-world server, stopped and stored once, and the API world that drove it."""

    state: StoredState
    api: ApiWorld

    @contextmanager
    def restored(self, directory: Path) -> Iterator[ApiWorld]:
        """A server of its own on a copy of the stored state (`capture_database`)."""
        with (
            capture_database(directory, self.state) as settings,
            TestClient(create_app(settings)) as client,
        ):
            yield replace(self.api, client=client, thread_body=deepcopy(self.api.thread_body))


@dataclass(frozen=True, slots=True)
class SeededLibrary(StoppedServer):
    """The world up to its seeded library: the costly part of every world."""

    library_project_id: str


@dataclass(frozen=True, slots=True)
class ReleasedWorld(StoppedServer):
    """The world up to its release and linked historians, before any export."""

    released: Released


@contextmanager
def capture_database(directory: Path, state: StoredState | None = None) -> Iterator[DmwSettings]:
    """Settings for a capture-world server on a fresh database and `directory`, holding a copy
    of `state` if given, with a new, empty Graph Store stand-in as its export target."""
    with (
        pytest.MonkeyPatch.context() as patch,
        GraphStoreStandIn(unused_local_port(), token=None) as stand_in,
    ):
        # Session fixtures start before the autouse `isolated_environment`.
        clear_dmw_environment(patch)
        patch.setattr("dmw.accounts.services.module.HydraEngine", lambda _url: FakeEngine())
        settings = capture_settings(directory, stand_in.endpoint)
        try:
            if state is not None:
                state.copy_into(settings, directory)
            yield settings
        finally:
            release_test_database(settings)


def capture_settings(directory: Path, graph_store_endpoint: str) -> DmwSettings:
    """The capture world's server: the Graph Store target, ResearchSpace and its identity."""
    return mongo_test_settings(
        directory,
        extra_configuration=f'''
            [threads.connector_hub]
            public_origin = "{SERVER_ORIGIN}"
            [data.identifiers]
            iri_base = "{IRI_BASE}"
            [[data.exports.targets]]
            id = "{TARGET}"
            title = "Fictional Graph Store"
            kind = "graph_store"
            endpoint = "{graph_store_endpoint}"
            bearer_token = ""
            [[data.companion_apps]]
            app_id = "researchspace"
            export_target = "{TARGET}"
            correction_workflow = ""
            correction_step = "correct"
            [accounts.companion_identity]
            engine_admin_url = "http://engine.invalid"
            issuer = "{ISSUER}"
            [[accounts.companion_identity.apps]]
            app_id = "researchspace"
            client_id = "fictional-researchspace"
            scopes = ["openid", "profile"]
            roles = ["dmw-editor"]
            service_token_sha256 = "{TOKEN_DIGEST}"
            {FAST_HASHING_CONFIGURATION}
            ''',
    )


@dataclass
class CaptureWorld:
    api: ApiWorld
    resources: ApplicationResources
    historians: tuple[Historian, Historian]
    outsider: Historian
    base: dict[str, JsonValue]
    version: dict[str, JsonValue]
    receipt: dict[str, JsonValue]
    app_settings: CompanionAppDataSettings

    @property
    def marker(self) -> str:
        return str(self.version["iri"])

    @property
    def entity(self) -> str:
        thread, entry = str(self.base["source"]).split("#")
        return self.resources.knowledge.iris.extracted_entity(
            ThreadId.parse(thread), int(entry), "ortwin"
        ).value

    def edit(self, name: str, *, person: Historian | None = None) -> CompanionCapture:
        historian = person or self.historians[0]
        value = capture(
            self.marker,
            replace_value(self.marker, self.entity, NAME, '"Ortwin Fabelmann"', f'"{name}"'),
        )
        return value.model_copy(
            update={
                "actor": value.actor.model_copy(
                    update={"issuer": historian.link.issuer, "subject": historian.link.app_subject}
                )
            }
        )

    def model_edit(self, label: str = "Human") -> CompanionCapture:
        return self.edit("unused").model_copy(
            update={
                "updates": (
                    replace_value(
                        self.marker,
                        f"{FICTIONAL_NAMESPACE}Person",
                        RDFS["label"].value,
                        '"Person"@en',
                        f'"{label}"@en',
                    ),
                )
            }
        )

    def model_patch(self, edit: CompanionCapture) -> PatchRdfItem:
        return self.proposal_patch(self.admission(edit).proposal)

    def proposal_patch(self, proposal: CompanionProposal) -> PatchRdfItem:
        graph = (*proposal.additions, *proposal.deletions)[0].graph.value
        iris = self.resources.knowledge.iris
        resolved = iris.resolve(graph.removeprefix(iris.base.value + "/"))
        assert isinstance(resolved, ItemVersionIri)
        return PatchRdfItem(
            kind=ProjectItemKind.ONTOLOGY_MODULE,
            item_id=resolved.reference.item_id,
            based_on=resolved.reference.version,
            add_turtle=canonical_n_triples(proposal.additions).decode(),
            remove_turtle=canonical_n_triples(proposal.deletions).decode(),
        )

    def model_change(self, edit: CompanionCapture) -> ChangeSetView:
        identifier = self.admission(edit).change_set_id
        assert identifier is not None
        assert self.api.client.portal is not None
        return self.api.client.portal.call(
            self.resources.content.project_change_sets.change_set_view,
            ChangeSetId.parse(identifier),
        )

    async def module_reference(self) -> VersionRef:
        content = self.resources.content.project_content
        version = await content.latest_version(ProjectId.parse(self.api.project_id))
        listing = await content.list_items(version, offset=0, limit=100)
        return next(
            item.reference for item in listing.items if item.kind is ProjectItemKind.ONTOLOGY_MODULE
        )

    def delivery_counts(self) -> tuple[int, int]:
        async def counts() -> tuple[int, int]:
            project = ProjectId.parse(self.api.project_id)
            threads = await self.resources.threads.reads.list_threads(project, limit=100)
            changes = await self.resources.content.project_change_sets.list_change_sets(
                project, state=None, limit=100
            )
            return len(threads), len(changes)

        assert self.api.client.portal is not None
        return self.api.client.portal.call(counts)

    def post(self, edit: CompanionCapture) -> dict[str, JsonValue]:
        return _ok(
            self.api.client.post(
                "/api/companion-apps/researchspace/captures",
                headers={"Authorization": f"Bearer {TOKEN}"},
                json=edit.model_dump(mode="json"),
            ),
            202,
        )

    def admission(self, edit: CompanionCapture) -> Admission:
        portal = self.api.client.portal
        assert portal is not None
        return portal.call(
            self.resources.knowledge.connected_apps.admission, APP.name, edit.capture_id
        )

    def configure(self, *, available: bool) -> CompanionProposals:
        settings = (
            self.app_settings
            if available
            else self.app_settings.model_copy(update={"correction_workflow": ""})
        )

        def now() -> datetime:
            return datetime.now(UTC)

        proposals = CompanionProposals(
            accounts=self.resources.accounts,
            content=self.resources.content,
            knowledge=self.resources.knowledge,
            threads=self.resources.threads,
            apps=(settings,),
            now=now,
        )
        self.resources = replace(self.resources, companion_proposals=proposals)
        self.api.client.app_state["application_resources"] = self.resources
        return proposals


def release(api: ApiWorld, library_project_id: str) -> Released:
    """On a server holding the seeded library: extract an entry with it, accept and release
    the result, and link two member historians and an outsider."""
    library_thread(api, library_project_id)
    seed_api = DmwApiClient(TestClientTransport(api.client))
    seed_api.log_in(CURATOR_EMAIL, PASSWORD)
    workflow = seed_api.item_reference(library_project_id, "01a15ec0-9928-7280-ba3b-cedf2aabee48")
    assert workflow is not None
    # Existing "Correct knowledge data" Workflow: key `correct`, review_output over
    # instance_data from @fork_point. A same-Workflow fork deliberately starts no step.
    settings = CompanionAppDataSettings(
        app_id=APP.name,
        export_target=TARGET,
        correction_workflow=workflow,
        correction_step="correct",
    )
    with connected_connector(api) as connector:
        start = _started_turn(api, connector)
        prepare(connector, start)
        next_start = receive_until(connector, "turn.start")["payload"]
        assert isinstance(next_start, dict)
        start = next_start
        accept_turn(connector, start)
        submitted = _tool(
            api,
            str(at(start, "mcp", "token")),
            "submit_instance_data",
            {
                "prefixes": "",
                "statements": [
                    _statement(
                        f"<urn:dmw:entity:ortwin> a <{FICTIONAL_NAMESPACE}Person> .",
                        "head",
                        "Ortwin Fabelmann",
                    ),
                    _statement(
                        f'<urn:dmw:entity:ortwin> <{NAME}> "Ortwin Fabelmann" .',
                        "head",
                        "Ortwin Fabelmann",
                    ),
                ],
            },
        )
        assert submitted["isError"] is False, submitted
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")
    (base,) = extractions(api)
    resources = api.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    accept_in_module_d(api, resources, str(base["source"]), "Fictional source checked.")
    released = _ok(
        api.client.post(
            f"/api/projects/{api.project_id}/releases",
            headers=api.headers,
            json={
                "metadata": {"title": "Fictional captures", "licence": "CC-BY-4.0"},
                "members": [base["source"]],
                "expected_latest_version": 0,
            },
        ),
        201,
    )
    admin_id = str(
        at(_ok(api.client.get("/api/accounts/sessions/current", headers=api.headers)), "user", "id")
    )

    async def link(user_id: str) -> CompanionActorLink:
        principal = await resources.accounts.users.active_principal(UserId.parse(admin_id))
        assert isinstance(principal, Principal)
        users = await resources.accounts.users.list_users(principal)
        user = next(user for user in users if str(user.id) == user_id)
        return await resources.accounts.companion_identity.link_for_login(APP, user)

    people = []
    for name in ("hanna", "hugo", "outsider"):
        _, user_id = _member(
            api,
            f"{name}@example.invalid",
            None
            if name == "outsider"
            else {
                "project_id": api.project_id,
                "role": "contributor",
            },
        )
        assert api.client.portal is not None
        people.append(Historian(user_id, api.client.portal.call(link, user_id)))
    return Released(base, str(released["dataset_id"]), (people[0], people[1]), people[2], settings)


def exported(api: ApiWorld, released: Released) -> CaptureWorld:
    """The released world exported to its server's Graph Store, with saves delivered."""
    versions = f"/api/datasets/{released.dataset_id}/versions"
    version = _ok(api.client.get(f"{versions}/1", headers=api.headers))
    receipt = _ok(
        api.client.post(f"{versions}/1/exports", headers=api.headers, json={"target_id": TARGET}),
        201,
    )
    assert receipt["state"] == "succeeded"
    resources = api.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    world = CaptureWorld(
        api,
        resources,
        released.historians,
        released.outsider,
        deepcopy(released.base),
        version,
        receipt,
        released.app_settings,
    )
    world.configure(available=True)
    return world


async def bind_label_triggers(world: CaptureWorld) -> None:
    """Use the real library AL-2 shape with a fictional project's label trigger role."""
    content = world.resources.content
    project = ProjectId.parse(world.api.project_id)
    version = await content.project_content.latest_version(project)
    listing = await content.project_content.list_items(version, offset=0, limit=100)
    binding = next(item for item in listing.items if item.name == "Fictional bindings")
    stored = await content.project_content.open_item(binding.reference)
    assert isinstance(stored, ProcessItemVersion)
    assert isinstance(stored.content, ArtifactContent)
    body = stored.content.model_dump(mode="json")
    data = body["content"]
    assert isinstance(data, dict)
    roles = data["roles"]
    assert isinstance(roles, dict)
    properties = ItemId.generate()
    roles["term_properties"] = str(properties)
    actor = UserId.parse(world.historians[0].user_id)
    change = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Bind fictional label triggers",
        actor=actor,
        edits=(
            CreateItem(
                ArtifactContent.model_validate(
                    {
                        "kind": "artifact",
                        "name": "Fictional term properties",
                        "description": "Label triggers for the fictional alignment check.",
                        "media_type": "application/json",
                        "schema": "dmw-term-properties/1",
                        "derived_from": [],
                        "content": {"roles": {"trigger": [RDFS["label"].value]}},
                    }
                ),
                item_id=properties,
            ),
            ReplaceItem(
                binding.item_id, ArtifactContent.model_validate(body), binding.reference.version
            ),
        ),
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        change.record.change_set_id,
        reviewed_head=change.diff.head,
        actor=actor,
        reason="Fictional test setup.",
    )


async def propose_unaligned_term(world: CaptureWorld, turtle: str) -> ChangeSetView:
    """CP-5 cannot map an undeclared subject; B's explicit module patch can."""
    await bind_label_triggers(world)
    reference = await world.module_reference()
    return await world.resources.content.project_change_sets.propose_change_set(
        project_id=ProjectId.parse(world.api.project_id),
        title="New unaligned fictional term",
        actor=UserId.parse(world.historians[0].user_id),
        edits=(
            PatchRdfItem(
                ProjectItemKind.ONTOLOGY_MODULE, reference.item_id, reference.version, turtle, ""
            ),
        ),
        admit_pins=admit_any_pins,
    )


def accept_in_module_d(
    api: ApiWorld, resources: ApplicationResources, source: str, comment: str
) -> ExtractionRecord:
    """Setup only: the result accepted in module D by the administrator, as its acceptance
    step would accept it (ADR-0026 slice 3a; the step itself is tested in Threads)."""
    current = _ok(api.client.get("/api/accounts/sessions/current", headers=api.headers))
    curator = UserId.parse(str(at(current, "user", "id")))
    assert api.client.portal is not None
    decided = api.client.portal.call(
        partial(
            resources.knowledge.extractions.decide,
            ResultKey.parse(source),
            kind=CurationDecisionKind.ACCEPT,
            comment=comment,
            curator=curator,
        )
    )
    return decided.record
