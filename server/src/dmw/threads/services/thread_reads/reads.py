"""Reading Threads: one Thread's state, its path in pages, a project's Threads, search
(`search.py`), the HTML pages tool turns rendered, and the facts provenance is built from
(threads.md T-13, T-14, T-15)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from dmw.threads.capabilities.route_status import turn_route_unavailability
from dmw.threads.domain.answering import waiting_for_sender
from dmw.threads.domain.entries import UserAuthor
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import run_skips
from dmw.threads.domain.saved_picks import offers_a_save
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    StepOutputPayload,
    ToolCallPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.preparation.wiring_facts import wiring_facts, with_run_values
from dmw.threads.protocol.turns import TurnKind
from dmw.threads.services.thread_log.guards import thread_not_found
from dmw.threads.services.thread_reads.listings import closed_of, listings_of
from dmw.threads.services.thread_reads.read_values import (
    ConnectorStatus,
    SearchHit,
    ThreadSearchPage,
)
from dmw.threads.services.thread_reads.request_translations import RequestTranslationFill
from dmw.threads.services.thread_reads.search import search_page

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.process import StepPlan
    from dmw.content.public.project import AnnotationSetChoice
    from dmw.content.public.services import StartHold
    from dmw.kernel.ids import ItemId, ProjectId, UserId
    from dmw.threads.domain.capability_basis import RouteUnavailability
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.recordings import ImportedExample
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.domain.settings import StepRoute, ThreadBindings
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.live.messages import ThreadListing
    from dmw.threads.persistence.html_pages import HtmlPageFilter, HtmlPageListing, KeptHtmlPage
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.preparation.prompt_parts import PromptParts
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility
    from dmw.threads.services.turns.runner_parts import LoadedThread

RECENT_WORKFLOWS_LIMIT: Final = 10
"""The most recently started Workflows one request may ask for: each is one indexed read."""


@dataclass(frozen=True, slots=True)
class ThreadOverview:
    loaded: LoadedThread
    connector_online: bool
    serves_participants: bool
    """The attached connector also runs other participants' turns (a server host); a PC's
    runs only its host's (FR-THREAD-4 as amended by R2)."""
    waiting_for_sender: tuple[int, ...]
    """Messages that wait until their sender holds the Thread, by entry number (T-6)."""
    route_unavailable_because: RouteUnavailability | None
    """Why the attached connector can't run the Thread's replies now (`ThreadFacts`)."""
    offers_a_save: bool
    """Whether a save as a Workflow takes any entry of the path (R-8)."""
    imported_example: ImportedExample | None = None
    """Set when the Thread was imported as a saved example run, not run here."""
    open_records: Mapping[str, TurnRecord] = field(default_factory=dict)
    """The records of its open turn and of its agent's open tool runs (`run_tool`), by turn
    ID, from one read (WD-4 L-2a): what each one's display state is read from. A turn whose
    record isn't written yet has none."""

    @property
    def open_turn(self) -> TurnRecord | None:
        """The open turn's record; `None` without an open turn or while it is written."""
        open_turn = self.loaded.view.open_turn
        return None if open_turn is None else self.open_records.get(open_turn.turn_id)

    @property
    def waiting(self) -> tuple[TurnRecord, ...]:
        """The open turn and its agent's tool runs that wait for their tool's approval on the
        host's PC or for a free slot there (TR-B1-01, X-2, connector.md TA-6), oldest first."""
        return tuple(
            sorted(
                (record for record in self.open_records.values() if record.wait is not None),
                key=lambda record: record.created_at,
            )
        )

    @property
    def run_skips(self) -> Mapping[str, tuple[str, ...]]:
        """For each step of its Workflow, the steps on request a run to it skips (PC-4)."""
        outline = self.loaded.outline
        return {} if outline is None else run_skips(outline, self.loaded.needed_steps)


@dataclass(frozen=True, slots=True)
class TurnProvenance:
    """The recorded facts of one turn, for module D's PROV-O (FR-DATA-3). Never from model
    text: only entries, versions, route, agent, host and connector."""

    turn_id: str
    thread_id: str
    request: ThreadEntry
    result: ThreadEntry | None
    tool_calls: tuple[ThreadEntry, ...]
    outputs: tuple[ThreadEntry, ...]
    covered_message_authors: tuple[str, ...]
    references_read: tuple[str, ...]
    host: str
    connector_id: str | None


@dataclass(frozen=True, slots=True)
class ThreadStepPlan:
    plan: StepPlan
    runs_with: StepRoute | None
    """The route an agent step runs with (`dmwp:runsWith`), from the Thread's settings; `None`
    for other steps."""


@final
class ThreadReads:
    __slots__ = ("_context", "_translations", "visibility")

    def __init__(self, context: ServiceContext, visibility: RunVisibility) -> None:
        self._context = context
        self.visibility: Final = visibility
        """Which Runs a reader reads; every list and search here reads through it."""
        self._translations = RequestTranslationFill(context)

    async def overview(self, thread_id: ThreadId) -> ThreadOverview:
        loaded = await self._context.runner.load(thread_id)
        view = loaded.view
        attached = view.attached_connector
        # The path says which turns are open: a result entry closes its turn before its record
        # is final (`TurnResults._record`). Their records come in one read.
        open_ids = {
            *view.open_called_runs,
            *([] if view.open_turn is None else [view.open_turn.turn_id]),
        }
        records = await self._context.storage.turns.find_many(
            [TurnId.parse(turn_id) for turn_id in sorted(open_ids)]
        )
        serves_participants = await self._context.runner.route_sharing.serves_participants(view)
        return ThreadOverview(
            loaded=loaded,
            connector_online=(
                attached is not None
                and self._context.presence.is_online(ConnectorId.parse(attached))
            ),
            serves_participants=serves_participants,
            waiting_for_sender=waiting_for_sender(
                view.uncovered_messages, host=view.host, serves_participants=serves_participants
            ),
            route_unavailable_because=await self._reply_route_unavailability(view),
            offers_a_save=offers_a_save(loaded.path),
            imported_example=await self._context.storage.imports.find(thread_id),
            open_records={str(record.turn_id): record for record in records},
        )

    async def _reply_route_unavailability(self, view: PathView) -> RouteUnavailability | None:
        """Why the attached connector's latest report can't run the Thread's replies now."""
        routes = view.settings.routes_for(None)
        if view.attached_connector is None or not routes:
            return None
        stored = await self._context.storage.reports.find(
            ConnectorId.parse(view.attached_connector)
        )
        if stored is None:
            return None
        return turn_route_unavailability(
            routes, stored.capability_report(), view.settings.agent_setup
        )

    async def annotation_set_choices(
        self, bindings: ThreadBindings
    ) -> tuple[AnnotationSetChoice, ...]:
        """The annotation sets a Run on `bindings` may give an annotations input, each with its
        fit as module B decides it (#230). The caller checked the bindings."""
        return await self._context.content.examples.annotation_set_choices(
            CollectionVersionRef.parse(bindings.content_version), bindings.bound_documents
        )

    async def step_plans(
        self,
        thread_id: ThreadId,
        *,
        step_key: str | None = None,
        values: Mapping[str, JsonValue] | None = None,
    ) -> tuple[ThreadStepPlan, ...]:
        """Each step of the Thread's Workflow as module B plans it with what has run: where
        each input's value comes from, which steps it waits for, and what it asks for on
        their behalf (ADR-0032 D7; Johannes, 27 Oct, point 8); an agent step with the route
        it runs on (F106). `values`: a run's values for `step_key`'s inputs, by name, as a
        run would take them over the start's. None for a free Thread."""
        loaded = await self._context.runner.load(thread_id)
        view = loaded.view
        if view.workflow is None:
            return ()
        plans = await self._context.content.process_contracts.step_plans(
            CollectionVersionRef.parse(view.bindings.content_version),
            VersionRef.parse(view.workflow),
            with_run_values(wiring_facts(view, loaded.retried, previews=True), step_key, values),
        )
        return tuple(
            ThreadStepPlan(
                plan=plan,
                runs_with=None
                if plan.llm_requirements is None
                else view.settings.step_route(plan.key),
            )
            for plan in plans
        )

    async def prompt_parts(
        self,
        thread_id: ThreadId,
        step_key: str,
        *,
        reader: UserId,
        values: Mapping[str, JsonValue] | None = None,
    ) -> PromptParts:
        """Each part an agent step's prompt fills itself, and the prompt, as `reader`'s run
        would fill them now (F148): with `values` for its inputs as the run would take them,
        else the Run's own values for it. Writes nothing."""
        loaded = await self._context.runner.load(thread_id)
        plan = self._context.runner.plan(
            loaded,
            turn_kind=TurnKind.STEP,
            step_key=step_key,
            covers=(),
            requested_by=reader,
            input_values=values,
        )
        return await self._context.runner.prompt_parts(loaded, plan)

    async def connector_status(self, connector_id: ConnectorId) -> ConnectorStatus:
        stored = await self._context.storage.reports.find(connector_id)
        presence = self._context.presence
        online = presence.is_online(connector_id)
        return ConnectorStatus(
            online=online,
            last_seen_at=(
                presence.last_seen_at(connector_id)
                if online
                else stored.last_seen_at
                if stored is not None
                else None
            ),
            report=stored.capability_report() if stored is not None else None,
            report_received_at=stored.received_at if stored is not None else None,
        )

    async def record(self, thread_id: ThreadId) -> ThreadRecord:
        thread = await self._context.storage.threads.find(thread_id)
        if thread is None:
            raise thread_not_found(thread_id)
        return thread

    async def closed_among(self, thread_ids: Sequence[ThreadId]) -> frozenset[ThreadId]:
        """Which of these Runs are closed, in one read (`closed_of`)."""
        return closed_of(await self._context.storage.threads.find_many(thread_ids))

    async def entries(self, thread_id: ThreadId, *, after: int, limit: int) -> list[ThreadEntry]:
        """A page of the path after entry `after`."""
        return await self.entries_of(await self.record(thread_id), after=after, limit=limit)

    async def entries_of(
        self, thread: ThreadRecord, *, after: int, limit: int
    ) -> list[ThreadEntry]:
        """`entries`, for a caller that holds the Thread's record."""
        page = min(max(limit, 1), self._context.policy.maximum_entries_per_page)
        return await self._translations.filled(
            thread, await self._context.log.read_path(thread, after=max(after, 0), limit=page)
        )

    async def list_threads(
        self,
        project_id: ProjectId,
        *,
        reader: UserId,
        limit: int,
        following: ItemId | None = None,
    ) -> list[ThreadListing]:
        """The project's Threads the reader reads as the list shows them, or only `following`'s
        Runs (#192)."""
        storage = self._context.storage
        page = min(max(limit, 1), self._context.policy.maximum_entries_per_page)
        found = await storage.threads.list_of_project(
            project_id,
            runs=await self.visibility.scope(reader, (project_id,)),
            limit=page,
            following=following,
        )
        return await listings_of(storage, found)

    async def count_following(
        self, project_id: ProjectId, workflow: ItemId, *, reader: UserId
    ) -> int:
        """Of the project's Runs that the reader reads, how many follow the Workflow now,
        whatever a page holds."""
        return await self._context.storage.threads.count_following(
            project_id, workflow, runs=await self.visibility.scope(reader, (project_id,))
        )

    async def recent_workflows(
        self, project_id: ProjectId, among: frozenset[ItemId], *, reader: UserId, limit: int
    ) -> list[ItemId]:
        """Of the Workflow items `among`, those the Runs the reader reads were started from most
        recently, newest start first, each once: what a Workflow list offers as recently used,
        among the Workflows it could show there (F123)."""
        runs = await self.visibility.scope(reader, (project_id,))
        return await self._context.storage.threads.recent_workflow_items(
            project_id, among, runs=runs, limit=min(max(limit, 1), RECENT_WORKFLOWS_LIMIT)
        )

    async def start_hold(self, project_id: ProjectId) -> StartHold | None:
        """What holds every new Run in the project, as a start is refused for it (V21)."""
        return await self._context.content.process_ontology.start_hold(project_id)

    async def listing(self, thread_id: ThreadId) -> ThreadListing | None:
        """One Thread's list line; `None` while its start is still being written."""
        record = await self._context.storage.threads.find(thread_id)
        if record is None:
            return None
        (listed,) = await listings_of(self._context.storage, [record])
        return listed

    async def titles(
        self, thread_ids: Collection[ThreadId], *, reader: UserId
    ) -> dict[ThreadId, str]:
        """The titles of the Runs among `thread_ids` the reader reads, in one read: what names
        the Run a result came from where results are chosen."""
        found = await self._context.storage.threads.find_many(sorted(set(thread_ids), key=str))
        runs = await self.visibility.scope(reader, {record.project_id for record in found})
        return {
            record.thread_id: record.title
            for record in found
            if runs.covers(record.project_id, record.thread_id)
        }

    async def workflows_at(
        self, project_id: ProjectId, entries: Collection[ThreadEntryRef], reader: UserId
    ) -> dict[ThreadEntryRef, str]:
        """The Workflow version each entry's Run followed at that entry, whatever it follows now.
        An entry is left out when it is on no Run of this project the reader reads, or when its
        Run followed no Workflow there. A turn's entry names the Workflow only where the turn
        ran the step version the Workflow has under that key."""
        runs = await self.visibility.readable(
            {(project_id, entry.thread_id) for entry in entries}, reader
        )
        followed: dict[ThreadEntryRef, str] = {}
        for thread in runs.values():
            asked = {entry for entry in entries if entry.thread_id == thread.thread_id}
            last = max(entry.entry_number for entry in asked)
            path = await self._context.log.read_path(thread, limit=last)
            for entry in asked:
                prefix = path[: entry.entry_number]
                if len(prefix) < entry.entry_number or prefix[-1].number != entry.entry_number:
                    continue
                view = fold_path(prefix, None, first_own_number=thread.first_own_number)
                if view.workflow and view.workflow_active and await self._ran_its_step(prefix):
                    followed[entry] = view.workflow
        return followed

    async def _ran_its_step(self, path: Sequence[ThreadEntry]) -> bool:
        """Whether the last entry is of no turn, or its turn ran the step version the Workflow
        has under that key; not where the Workflow no longer resolves."""
        asks = TurnRequestedPayload | ToolTurnRequestedPayload
        asked = {e.payload.turn_id: e.payload for e in path if isinstance(e.payload, asks)}
        last = path[-1].payload
        turn = last.turn_id if isinstance(last, asks) else _turn_of(path[-1])
        if turn is None:
            return True
        try:
            outline = await self._context.outlines.path_outline(path)
        except DmwError as error:
            if error.code is not ErrorCode.DEFINITION_INVALID:
                raise
            return False
        ran = asked.get(turn)
        step = outline.step(ran.step_key) if outline and ran and ran.step_key else None
        return step is not None and ran is not None and ran.step == str(step.step)

    async def html_pages(
        self, project_id: ProjectId, filters: HtmlPageFilter, *, reader: UserId, limit: int
    ) -> list[HtmlPageListing]:
        """The rendered pages of the project's Runs the reader reads that `filters` keeps,
        newest first."""
        page = min(max(limit, 1), self._context.policy.maximum_entries_per_page)
        return await self._context.storage.html_pages.newest(
            project_id, filters, runs=await self.visibility.scope(reader, (project_id,)), limit=page
        )

    async def html_page(self, thread_id: ThreadId, entry_number: int) -> KeptHtmlPage:
        """The page an output entry names."""
        found = await self._context.storage.html_pages.find(thread_id, entry_number)
        if found is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This entry names no kept HTML page.",
                details={"resource_kind": "html_page", "thread_id": str(thread_id)},
            )
        return found

    async def forks_of(self, thread_id: ThreadId, *, reader: UserId) -> list[ThreadListing]:
        """The forks of the Thread the reader reads."""
        storage = self._context.storage
        runs = await self.visibility.scope(reader, ((await self.record(thread_id)).project_id,))
        return await listings_of(storage, await storage.threads.list_forks_of(thread_id, runs=runs))

    async def search(self, runs: RunScope, query: str, *, limit: int) -> list[SearchHit]:
        return list((await self.search_page(runs, query, limit=limit)).hits)

    async def search_page(
        self,
        runs: RunScope,
        query: str,
        *,
        limit: int,
        offset: int = 0,
        exclude_thread: ThreadId | None = None,
    ) -> ThreadSearchPage:
        """Titles, then owning entries, each once (`search.search_page`)."""
        return await search_page(
            self._context.storage, runs, query, limit=limit, offset=offset, exclude=exclude_thread
        )

    async def turn_provenance(self, turn_id: TurnId) -> TurnProvenance:
        storage = self._context.storage
        turn = await storage.turns.find(turn_id)
        if turn is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No turn has this ID.",
                details={"resource_kind": "turn", "turn_id": str(turn_id)},
            )
        loaded = await self._context.runner.load(turn.thread_id)
        request = next(entry for entry in loaded.path if entry.number == turn.request_entry)
        own = [entry for entry in loaded.path if _turn_of(entry) == str(turn_id)]
        result = next((e for e in own if isinstance(e.payload, TurnFinishedPayload)), None)
        tool_calls = tuple(e for e in own if isinstance(e.payload, ToolCallPayload))
        outputs = tuple(e for e in own if isinstance(e.payload, StepOutputPayload))
        payload = request.payload
        covered = payload.covers if isinstance(payload, TurnRequestedPayload) else ()
        authors = tuple(
            entry.author.user_id
            for entry in loaded.path
            if entry.number in covered
            and isinstance(entry.payload, MessagePayload)
            and isinstance(entry.author, UserAuthor)
        )
        references: set[str] = set()
        if isinstance(payload, TurnRequestedPayload):
            for use in payload.versions_used.placeholders:
                references.update(use.references_read)
        for call in tool_calls:
            if isinstance(call.payload, ToolCallPayload):
                references.update(call.payload.references_read)
        return TurnProvenance(
            turn_id=str(turn_id),
            thread_id=str(turn.thread_id),
            request=request,
            result=result,
            tool_calls=tool_calls,
            outputs=outputs,
            covered_message_authors=authors,
            references_read=tuple(sorted(references)),
            host=str(turn.host),
            connector_id=str(turn.connector_id) if turn.connector_id is not None else None,
        )


def _turn_of(entry: ThreadEntry) -> str | None:
    payload = entry.payload
    if isinstance(payload, TurnFinishedPayload | ToolCallPayload | StepOutputPayload):
        return payload.turn_id
    return None
