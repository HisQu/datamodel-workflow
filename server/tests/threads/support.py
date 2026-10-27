"""A fictional world for module C's tests: a project with a corpus of one invented register
entry, a label list, an isolated annotation step and a one-step Workflow, Threads stored
in a disposable MongoDB, fake ports for module A, and a fake connector socket.

Nothing here contacts a provider or a real connector; every name and text is made up.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

from dmw.content import build_content_module_from_parts
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.search.sqlite_corpus_search import SqliteCorpusSearch
from dmw.data import (
    CurationState,
    ExtractionFacts,
    ExtractionRecord,
    GraphDigests,
    RecordedExtraction,
    build_check_engine,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.ids import (
    AgentSessionKey,
    ConnectorId,
    ProjectId,
    ThreadId,
    TurnId,
    UserId,
    generate_uuid7,
)
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import (
    AgentRoute,
    AnsweringPolicy,
    AuthenticatedConnectorIdentity,
    BinaryFrame,
    CloseCode,
    CuratorStanding,
    IssuedSessionToken,
    ReceivedFrame,
    SocketClosed,
    TextFrame,
    ThreadBindings,
    ThreadSettings,
    ThreadsStepCatalogue,
    ToolUploadGrant,
    TurnTools,
    build_threads_module,
)
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.support import FixedProjectCurators, version_store_provider
from tests.support import FakeLibraryPins, admit_any_pins
from tests.threads.fictional_threads import (
    AGENT_ID,
    ANNOTATION_PROMPT,
    LABELS,
    PROFILE,
    annotation_step,
    one_step_workflow,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemLocation
    from dmw.content.public.reviews import ReviewDecisionKind
    from dmw.data import EmbeddedCheckEngine, ResultReference
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads import ThreadsModule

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


@dataclass
class FakeTokens:
    """Module A's scoped tokens: issued tokens are fictional strings; revocations noted."""

    issued: dict[str, AgentSessionKey] = field(default_factory=dict)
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
    ) -> IssuedSessionToken:
        del host, project_id, thread_id, connector_id
        token = f"dmwm_fictional{len(self.issued)}"
        self.issued[token] = session_key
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


class FakeParticipants:
    async def display_names(self, user_ids: Collection[UserId]) -> Mapping[str, str]:
        return {str(user_id): f"Fictional user {str(user_id)[-4:]}" for user_id in user_ids}

    async def project_name(self, project_id: ProjectId) -> str | None:
        return f"Fictional library {str(project_id)[-4:]}"


@dataclass
class FakeCuration:
    """Module A's curation answers: each curator here curates every touched item."""

    curators: set[UserId] = field(default_factory=set)

    async def standing(
        self,
        project_id: ProjectId,
        actor: UserId,
        touched: Sequence[ItemLocation],
        decision: ReviewDecisionKind,
    ) -> CuratorStanding:
        del project_id, decision
        if actor not in self.curators:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "Not a fictional curator.")
        return CuratorStanding(
            covered_items=frozenset(touched), grants=(), second_reviewer_required=False
        )


@dataclass
class FakeKnowledgeIntake:
    """Module D's extraction results: notes the facts module C hands over (K-2)."""

    recorded: list[ExtractionFacts] = field(default_factory=list)

    async def record(self, facts: ExtractionFacts) -> RecordedExtraction:
        self.recorded.append(facts)
        return RecordedExtraction(
            record=ExtractionRecord(
                facts=facts,
                state=CurationState.PROPOSED,
                digests=GraphDigests(
                    mapping_version="dmw-provenance@1",
                    assertion="sha256:" + "0" * 64,
                    provenance="sha256:" + "0" * 64,
                    quads=0,
                ),
                recorded_at=facts.recorded_at,
                decisions=(),
            ),
            created=True,
        )

    async def view(self, source: ResultReference) -> ExtractionRecord:
        for facts in self.recorded:
            if str(facts.key) == str(source):
                return (await self.record(facts)).record
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No extraction result.",
            details={"resource_kind": "extraction"},
        )


class FakeConnectorSocket:
    """The hub's socket port, driven by a test: frames in through a queue, out to a list."""

    def __init__(self) -> None:
        self.inbound: asyncio.Queue[ReceivedFrame] = asyncio.Queue()
        self.sent: list[dict[str, JsonValue]] = []
        self.closed_with: CloseCode | None = None
        self._new_message = asyncio.Event()

    async def receive(self) -> ReceivedFrame:
        if self.closed_with is not None:
            return SocketClosed()
        return await self.inbound.get()

    async def send(self, text: str) -> None:
        if self.closed_with is not None:
            message = "socket closed"
            raise ConnectionError(message)
        self.sent.append(json.loads(text))
        self._new_message.set()

    async def close(self, code: CloseCode) -> None:
        if self.closed_with is None:
            self.closed_with = code
            self.inbound.put_nowait(SocketClosed())
        self._new_message.set()

    def push(self, message_type: str, payload: Mapping[str, object]) -> str:
        message_id = str(generate_uuid7())
        self.inbound.put_nowait(
            TextFrame(
                compact_json_text(
                    {
                        "protocol": "dmw-connector/1",
                        "message_id": message_id,
                        "type": message_type,
                        "sent_at": "2026-10-19T12:00:00.000Z",
                        "in_reply_to": None,
                        "payload": payload,
                    }
                )
            )
        )
        return message_id

    def push_binary(self) -> None:
        self.inbound.put_nowait(BinaryFrame())

    def of_type(self, message_type: str) -> list[dict[str, JsonValue]]:
        return [message for message in self.sent if message["type"] == message_type]

    async def wait_for(self, message_type: str, count: int = 1, within: float = 5) -> None:
        async def until() -> None:
            while len(self.of_type(message_type)) < count:
                self._new_message.clear()
                await self._new_message.wait()

        await asyncio.wait_for(until(), within)


def _new(view: ChangeSetView, kind: ProjectItemKind) -> str:
    (reference,) = (item.new for item in view.diff.items if item.kind is kind)
    assert reference is not None
    return str(reference)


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
    project_id: ProjectId
    host: UserId
    connector_id: ConnectorId
    bindings: ThreadBindings
    workflow: VersionRef
    document: VersionRef
    check_engine: EmbeddedCheckEngine
    connection: DatabaseConnection
    dmw_settings: DmwSettings

    def restarted(self) -> ThreadsModule:
        """A new module over the same database and fakes: the server after a restart."""
        return build_threads_module(
            self.connection,
            self.dmw_settings.threads,
            content=self.content,
            events=EventBus(),
            identity=self.identity,
            tokens=self.tokens,
            upload_tokens=self.upload_tokens,
            participants=FakeParticipants(),
            knowledge=self.knowledge,
            now=self.clock.now,
            server_version="0.1.0-test",
            library_pin_permission=self.pins,
            change_set_curation=self.curation,
        )

    def settings(self) -> ThreadSettings:
        return ThreadSettings(
            answering_policy=AnsweringPolicy.ADDRESSED_OR_STEP_DUE,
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
            provider=version_store_provider(settings.content.repositories_root_directory),
            records=InMemoryContentRecords(),
            check_engine=check_engine,
            step_catalogue=ThreadsStepCatalogue(),
            corpus_search=SqliteCorpusSearch(settings.content.search_index_directory),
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
            now=clock.now,
            server_version="0.1.0-test",
            library_pin_permission=pins,
            change_set_curation=curation,
        )
        await threads.ensure_storage_ready()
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


def threads_settings_toml() -> str:
    return f"""
        [threads]
        host_offline_grace_seconds = 60
        turn_orphan_timeout_seconds = 600

        [threads.connector_hub]
        public_origin = "{SERVER_ORIGIN}"
        """
