"""A fictional world for module C's tests: a project with a corpus of one invented register
entry, a label list, an isolated annotation step and a one-step Workflow, Threads stored
in a disposable MongoDB, fake ports for module A, and a fake connector socket.

Nothing here contacts a provider or a real connector; every name and text is made up.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

from dmw.content import build_content_module_from_parts, light_search_adapters
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.ids import (
    AgentSessionKey,
    ConnectorId,
    ItemId,
    ProjectId,
    ThreadId,
    TurnId,
    UserId,
)
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import (
    AgentRoute,
    AuthenticatedConnectorIdentity,
    IssuedSessionToken,
    MemoryRights,
    PersonalMemoryPolicyName,
    ThreadBindings,
    ThreadSettings,
    ThreadsStepCatalogue,
    ToolApprovalName,
    ToolUploadGrant,
    TurnTools,
    build_threads_module,
)
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import FixedProjectCurators, version_store_provider
from tests.support import FakeLibraryPins, admit_any_pins
from tests.threads.connector_socket import FakeConnectorSocket as FakeConnectorSocket  # noqa: PLC0414 - stable test support import
from tests.threads.curation_support import FakeCuration
from tests.threads.fictional_threads import (
    AGENT_ID,
    ANNOTATION_PROMPT,
    LABELS,
    PROFILE,
    annotation_step,
    one_step_workflow,
)
from tests.threads.knowledge_support import FakeKnowledgeIntake
from tests.threads.removed_projects import FakeProjectReaders, FakeRemovedProjects

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.data import EmbeddedCheckEngine
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads import RunPermission, ThreadsModule
    from dmw.threads.ports import PeoplePermissions, ProjectReaders

SERVER_ORIGIN: Final = "https://dmw.example.invalid"
VALID_SIGNATURE: Final = "valid-fictional-signature"


class FakeClock:
    """A clock tests move by hand; milliseconds only, as MongoDB stores them."""

    def __init__(self) -> None:
        self.current = datetime(2026, 10, 19, 12, 0, tzinfo=UTC)

    def now(self) -> datetime:
        self.current += timedelta(milliseconds=1)
        return self.current

    def advance(self, delta: timedelta) -> None:
        self.current += delta


@dataclass
class FakeIdentity:
    """Module A's connector identities: a signature is valid if it is the fictional one."""

    connectors: dict[ConnectorId, UserId] = field(default_factory=dict)
    revoked: set[ConnectorId] = field(default_factory=set)
    issued: list[str] = field(default_factory=list)
    approvals: dict[ConnectorId, ToolApprovalName] = field(default_factory=dict)
    """Each PC's tool approval setting; a PC not named here has the default, Automatic."""
    switched_off: dict[ConnectorId, frozenset[ItemId]] = field(default_factory=dict)
    """The tools each PC's owner switched off there; a PC not named here has none."""

    def issue_challenge(self) -> tuple[str, str]:
        nonce = f"nonce{len(self.issued)}"
        self.issued.append(nonce)
        return nonce, SERVER_ORIGIN

    async def authenticate(
        self, *, nonce: str, connector_id: ConnectorId, signature: str
    ) -> AuthenticatedConnectorIdentity:
        user = self.connectors.get(connector_id)
        if nonce not in self.issued or signature != VALID_SIGNATURE or user is None:
            raise DmwError(ErrorCode.AUTHENTICATION_REQUIRED, "Not authenticated.")
        if connector_id in self.revoked:
            raise DmwError(ErrorCode.CONNECTOR_REVOKED, "Revoked.")
        return AuthenticatedConnectorIdentity(connector_id=connector_id, user_id=user)

    async def is_active(self, connector_id: ConnectorId) -> bool:
        return connector_id in self.connectors and connector_id not in self.revoked

    async def tool_approval(self, connector_id: ConnectorId) -> ToolApprovalName:
        if not await self.is_active(connector_id):
            return "ask_in_app"
        return self.approvals.get(connector_id, "automatic")

    async def switched_off_tools(self, connector_id: ConnectorId) -> frozenset[ItemId]:
        if not await self.is_active(connector_id):
            return frozenset()
        return self.switched_off.get(connector_id, frozenset())


@dataclass
class FakeTokens:
    """Module A's scoped tokens: issued tokens are fictional strings; revocations noted."""

    issued: dict[str, AgentSessionKey] = field(default_factory=dict)
    skills_as_files: dict[AgentSessionKey, bool] = field(default_factory=dict)
    """Per session: its token says its skills are files in the Run's box (T-3c)."""
    revoked_sessions: set[AgentSessionKey] = field(default_factory=set)
    revoked_connectors: set[ConnectorId] = field(default_factory=set)

    async def issue(
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        session_key: AgentSessionKey,
        connector_id: ConnectorId,
        skills_as_files: bool,
    ) -> IssuedSessionToken:
        del host, project_id, thread_id, connector_id
        token = f"dmwm_fictional{len(self.issued)}"
        self.issued[token] = session_key
        self.skills_as_files[session_key] = skills_as_files
        return IssuedSessionToken(token=token, expires_at=datetime(2026, 10, 20, 0, 0, tzinfo=UTC))

    async def revoke_session(self, session_key: AgentSessionKey) -> None:
        self.revoked_sessions.add(session_key)

    async def revoke_thread(self, thread_id: ThreadId) -> None:
        del thread_id

    async def revoke_connector(self, connector_id: ConnectorId) -> None:
        self.revoked_connectors.add(connector_id)


@dataclass
class FakeUploadTokens:
    """Module A's upload tokens: fictional strings, matched exactly; revocations noted."""

    issued: dict[str, ToolUploadGrant] = field(default_factory=dict)
    revoked: set[str] = field(default_factory=set)
    """Tokens revoked: a revocation ends the turn's tokens issued so far, as module A's."""

    async def issue(
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        turn_id: TurnId,
        connector_id: ConnectorId,
    ) -> IssuedSessionToken:
        del host, project_id, thread_id
        token = f"dmwu_fictional{len(self.issued)}"
        self.issued[token] = ToolUploadGrant(turn_id=turn_id, connector_id=connector_id)
        return IssuedSessionToken(token=token, expires_at=datetime(2026, 10, 20, 0, 0, tzinfo=UTC))

    async def authenticate(self, token: str) -> ToolUploadGrant | None:
        return None if token in self.revoked else self.issued.get(token)

    async def revoke_turn(self, turn_id: TurnId) -> None:
        self.revoked.update(
            token for token, grant in self.issued.items() if grant.turn_id == turn_id
        )


ALL_MEMORY_RIGHTS: Final = MemoryRights(read=True, administer=True)


@dataclass
class FakeMemoryPermissions:
    """Module A's memory answers: every right and `keep` unless a test sets a user's."""

    rights_of: dict[UserId, MemoryRights] = field(default_factory=dict)
    personal_policies: dict[UserId, PersonalMemoryPolicyName] = field(default_factory=dict)

    async def rights(self, project_id: ProjectId, user: UserId) -> MemoryRights:  # noqa: ARG002 - one answer for every project
        return self.rights_of.get(user, ALL_MEMORY_RIGHTS)

    async def personal_policy(self, user: UserId) -> PersonalMemoryPolicyName:
        return self.personal_policies.get(user, "keep")


class FakeParticipants:
    async def display_names(self, user_ids: Collection[UserId]) -> Mapping[str, str]:
        return {str(user_id): f"Fictional user {str(user_id)[-4:]}" for user_id in user_ids}

    async def project_name(self, project_id: ProjectId) -> str | None:
        return f"Fictional library {str(project_id)[-4:]}"


def _new(view: ChangeSetView, kind: ProjectItemKind) -> str:
    (reference,) = (item.new for item in view.diff.items if item.kind is kind)
    assert reference is not None
    return str(reference)


@dataclass(frozen=True, slots=True)
class FakeLargeBatchRule:
    """A project's rule `large_batch_pilot_above` as module A would answer it; off by default."""

    above: int | None = None

    async def pilot_above(self, project_id: ProjectId) -> int | None:
        del project_id
        return self.above


@dataclass
class FakeRunPermissions:
    """Module A's decision on what a Run's Workflow needs (`RunPermissions`): only `holders`
    hold any of it."""

    holders: set[UserId] = field(default_factory=set)

    async def refusal(
        self, project_id: ProjectId, actor: UserId, needs: Collection[RunPermission]
    ) -> Mapping[str, JsonValue] | None:
        del project_id
        if not needs or actor in self.holders:
            return None
        return {"action": min(needs).value, "refusal": "missing_permission", "remedy": None}

    async def proposal_refusal(self, project_id: ProjectId, actor: UserId) -> None:
        """Everyone opens forks here, as module C's own tests count them."""
        del project_id, actor


@dataclass
class World:
    """Everything a test of module C needs, built over one disposable database."""

    threads: ThreadsModule
    content: ContentModule
    events: EventBus
    clock: FakeClock
    identity: FakeIdentity
    tokens: FakeTokens
    upload_tokens: FakeUploadTokens
    knowledge: FakeKnowledgeIntake
    pins: FakeLibraryPins
    curation: FakeCuration
    memory_permissions: FakeMemoryPermissions
    removed_projects: FakeRemovedProjects
    project_readers: FakeProjectReaders
    project_id: ProjectId
    host: UserId
    connector_id: ConnectorId
    bindings: ThreadBindings
    workflow: VersionRef
    document: VersionRef
    check_engine: EmbeddedCheckEngine
    connection: DatabaseConnection
    dmw_settings: DmwSettings
    restarts: list[ThreadsModule] = field(default_factory=list)
    """The modules `restarted` built, shut down with the world's own (`shut_down_threads`)."""

    async def shut_down_threads(self) -> None:
        """Shut down the world's module and each restarted one, once each: shutting down
        waits for what their runners still advance in the background (F162)."""
        modules = {id(module): module for module in (self.threads, *self.restarts)}
        for module in modules.values():  # by identity: a module holds unhashable fakes
            await module.shut_down()

    def restarted(
        self,
        *,
        run_permissions: FakeRunPermissions | None = None,
        people_permissions: PeoplePermissions | None = None,
        project_readers: ProjectReaders | None = None,
    ) -> ThreadsModule:
        """A new module over the same database and fakes: the server after a restart; with
        one of module A's ports given, one where that port decides."""
        module = build_threads_module(
            self.connection,
            self.dmw_settings.threads,
            content=self.content,
            events=EventBus(),
            identity=self.identity,
            tokens=self.tokens,
            upload_tokens=self.upload_tokens,
            participants=FakeParticipants(),
            knowledge=self.knowledge,
            accepted_instance_data=self.knowledge,
            now=self.clock.now,
            server_version="0.1.0-test",
            library_pin_permission=self.pins,
            change_set_curation=self.curation,
            result_curation=self.curation,
            memory_permissions=self.memory_permissions,
            removed_projects=self.removed_projects,
            project_readers=project_readers or self.project_readers,
            people_permissions=people_permissions,
            run_permissions=run_permissions,
        )
        module.batches.large_batches.attach(FakeLargeBatchRule())
        self.restarts.append(module)
        return module

    def settings(self) -> ThreadSettings:
        return ThreadSettings(
            route=AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None),
            step_routes={},
            permission_profile=PROFILE,
            reply_tools=TurnTools(dmw=["read_source_text"], skill_servers=[], agent_skills=[]),
            reply_item_kinds=(),
            agent_instructions=None,
            history_preamble="full_history@1",
        )


async def build_world(
    settings: DmwSettings, connection: DatabaseConnection, *, step_required: bool = False
) -> World:
    check_engine = build_check_engine(settings.data.checks)
    check_engine.start()
    events = EventBus()
    # Stop the engine if setup fails: callers start their teardown only after this returns.
    try:
        content = build_content_module_from_parts(
            settings.content,
            data_volume=DataVolume.of(settings.content),
            provider=version_store_provider(settings.content.repositories_root_directory),
            records=InMemoryContentRecords(),
            check_engine=check_engine,
            step_catalogue=ThreadsStepCatalogue(),
            **light_search_adapters(settings.content.search_index_directory),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
            events=events,
        )
        project_id = ProjectId.generate()
        host = UserId.generate()
        corpus = await content.corpora.create_corpus(
            project_id=project_id,
            name="Fictional register",
            segmentation=REGISTER_SEGMENTATION,
            actor=host,
        )
        imported = await content.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            request=CorpusImportRequest(
                records=REGISTER_RECORDS[:1], mode=ImportMode.UPSERT, segmentation=None
            ),
            expected_version=None,
            actor=host,
        )
        document = (
            await content.corpora.open_document_in_version(
                imported.version, imported.added_item_ids[0]
            )
        ).reference
        change_sets = content.project_change_sets
        view = await change_sets.propose_change_set(
            project_id=project_id,
            title="Add the fictional annotation Workflow",
            edits=[CreateItem(ANNOTATION_PROMPT), CreateItem(LABELS)],
            actor=host,
            admit_pins=admit_any_pins,
        )
        label_list = _new(view, ProjectItemKind.LABEL_LIST).split("@")[0]
        view = await change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[
                CreateItem(
                    annotation_step(
                        _new(view, ProjectItemKind.PROMPT), label_list, required=step_required
                    )
                )
            ],
            actor=host,
            admit_pins=admit_any_pins,
        )
        view = await change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[
                CreateItem(one_step_workflow(_new(view, ProjectItemKind.STEP), start="automatic"))
            ],
            actor=host,
            admit_pins=admit_any_pins,
        )
        content_version = CollectionVersionRef(
            collection_id=view.record.collection_id, commit=view.diff.head
        )
        clock = FakeClock()
        identity = FakeIdentity()
        tokens = FakeTokens()
        upload_tokens = FakeUploadTokens()
        knowledge = FakeKnowledgeIntake()
        pins = FakeLibraryPins()
        curation = FakeCuration()
        memory_permissions = FakeMemoryPermissions()
        removed_projects = FakeRemovedProjects()
        project_readers = FakeProjectReaders()
        connector_id = ConnectorId.generate()
        identity.connectors[connector_id] = host
        threads = build_threads_module(
            connection,
            settings.threads,
            content=content,
            events=events,
            identity=identity,
            tokens=tokens,
            upload_tokens=upload_tokens,
            participants=FakeParticipants(),
            knowledge=knowledge,
            accepted_instance_data=knowledge,
            now=clock.now,
            server_version="0.1.0-test",
            library_pin_permission=pins,
            change_set_curation=curation,
            result_curation=curation,
            memory_permissions=memory_permissions,
            removed_projects=removed_projects,
            project_readers=project_readers,
        )
        threads.batches.large_batches.attach(FakeLargeBatchRule())
        await threads.ensure_storage_ready()
        # The corpus's search is prepared in the background; the world's tests search it.
        await content.search_preparation.until_prepared()
        return World(
            threads=threads,
            content=content,
            events=events,
            clock=clock,
            identity=identity,
            tokens=tokens,
            upload_tokens=upload_tokens,
            knowledge=knowledge,
            pins=pins,
            curation=curation,
            memory_permissions=memory_permissions,
            removed_projects=removed_projects,
            project_readers=project_readers,
            project_id=project_id,
            host=host,
            connector_id=connector_id,
            bindings=ThreadBindings(
                content_version=str(content_version),
                corpus_version=str(imported.version),
                subject=str(document),
            ),
            workflow=VersionRef.parse(_new(view, ProjectItemKind.WORKFLOW)),
            document=document,
            check_engine=check_engine,
            connection=connection,
            dmw_settings=settings,
        )
    except BaseException:
        await check_engine.stop()
        raise


async def every_project(project_ids: Collection[ProjectId]) -> Collection[ProjectId]:
    """Which of them someone may read who reads every project (`Offers.open_offers_to`)."""
    return project_ids


def threads_settings_toml() -> str:
    return f"""
        [threads]
        host_offline_grace_seconds = 60
        turn_orphan_timeout_seconds = 600

        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        """
