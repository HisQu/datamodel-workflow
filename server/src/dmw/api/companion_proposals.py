"""Companion saves become DMW proposals (companion-proposals.md CP-1, CP-2, CP-12).

The API layer composes the three modules' public ports, as ADR-0025 §3 asks: module A
authenticates the app and resolves the person, module D admits the capture as a durable
proposal against its immutable publication, and module C carries the correction as the
person's answer to the "Correct knowledge data" step. Delivery runs after the admission
is durable, so a crash in between is recovered by `deliver_pending` without a second
answer: the fork and the answer are keyed by the capture ID. Model edits open a Thread
and a B change set; a durable client key makes B's opening call safe to recover.

Who may submit a correction from a companion app is ADR-0024's and ADR-0025's: an active,
linked account with `propose_change` in the publication's project.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts import Action, CompanionAppId, Principal, ProjectResource
from dmw.content.public.project import PatchRdfItem, ProjectItemKind
from dmw.content.public.services import NO_LIBRARY_PINS
from dmw.content.public.versioning import ChangeSetOrigin
from dmw.data import AdmissionState, ItemVersionIri, ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.rdf import Literal, canonical_n_triples
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads import (
    CorrectionBase,
    InstanceDataSet,
    InstanceEvidence,
    InstanceStatement,
    ThreadBindings,
    TurnKind,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from datetime import datetime

    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.data import (
        Admission,
        CompanionCapture,
        CompanionProposal,
        ExtractionFacts,
        KnowledgeData,
        RecordedStatement,
    )
    from dmw.kernel.config import CompanionAppDataSettings
    from dmw.kernel.ids import UserId
    from dmw.threads import ThreadsModule

_LOGGER: Final = logging.getLogger(__name__)
_DELIVERABLE: Final = frozenset({AdmissionState.RECORDED, AdmissionState.MODELLING_OPENING})
"""A failed delivery is not retried by the sweep: its reason (a disabled account, a removed
member, a changed Workflow) needs a person. An outage before B's opening call leaves it
recorded; a keyed opening can be recovered through B's idempotent public port."""
_FORK_KEY_PREFIX: Final = "companion-correction:"
_ANSWER_KEY_PREFIX: Final = "companion-answer:"


@dataclass(frozen=True, slots=True)
class SubmittedCapture:
    admission: Admission
    delivered: bool


@final
class CompanionProposals:
    __slots__ = (
        "_accounts",
        "_apps",
        "_content",
        "_delivery_lock",
        "_knowledge",
        "_now",
        "_threads",
    )

    def __init__(  # noqa: PLR0913 - public modules and delivery configuration, by keyword
        self,
        *,
        accounts: AccountsModule,
        content: ContentModule,
        knowledge: KnowledgeData,
        threads: ThreadsModule,
        apps: tuple[CompanionAppDataSettings, ...],
        now: Callable[[], datetime],
    ) -> None:
        self._accounts = accounts
        self._content = content
        self._delivery_lock = asyncio.Lock()
        self._knowledge = knowledge
        self._threads = threads
        self._apps = {app.app_id: app for app in apps}
        self._now = now

    async def submit(self, app_id: str, token: str, capture: CompanionCapture) -> SubmittedCapture:
        """Authenticate the app, resolve and authorize the person, admit the capture, then try
        to deliver it. The answer means "proposal recorded", never "accepted"."""
        app = CompanionAppId.parse(app_id)
        identity = self._accounts.companion_identity
        identity.authenticate_app(app, token)
        settings = self._apps.get(app.name)
        if settings is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This companion app is not set up to submit proposals.",
                details={"resource_kind": "companion_app"},
            )
        actor = await identity.resolve_actor(
            app, issuer=capture.actor.issuer, subject=capture.actor.subject
        )
        project_id, _, _ = await self._knowledge.connected_apps.publication_of(capture.marker_graph)
        principal = Principal(user_id=actor.user.id, account_role=actor.user.account_role)
        await self._accounts.access.require(
            principal, Action.PROPOSE_CHANGE, ProjectResource(project_id)
        )
        admission = await self._knowledge.connected_apps.admit(
            capture,
            app_id=app.name,
            target_id=settings.export_target,
            actor_user_id=actor.user.id,
            now=self._now(),
        )
        await self._deliver(admission, settings)
        current = await self._knowledge.connected_apps.admission(app.name, capture.capture_id)
        return SubmittedCapture(
            admission=current,
            delivered=current.state
            in {AdmissionState.DELIVERED, AdmissionState.ROUTED_TO_MODELLING},
        )

    async def deliver_pending(self) -> int:
        """Deliver recorded proposals and recover keyed model openings."""
        delivered = 0
        for admission in await self._knowledge.connected_apps.pending_deliveries():
            settings = self._apps.get(admission.proposal.app_id)
            if await self._deliver(admission, settings):
                delivered += 1
        return delivered

    async def _deliver(
        self, admission: Admission, settings: CompanionAppDataSettings | None
    ) -> bool:
        # Serialize submit and the local sweep, and re-read after waiting. The durable
        # opening transition records the origin; B deduplicates calls across processes.
        async with self._delivery_lock:
            current = await self._knowledge.connected_apps.admission(
                admission.proposal.app_id, admission.proposal.delegation_ref
            )
            return await self._deliver_current(current, settings)

    async def _deliver_current(
        self, admission: Admission, settings: CompanionAppDataSettings | None
    ) -> bool:
        proposal = admission.proposal
        if (
            admission.state is AdmissionState.MODELLING_OPENING
            and admission.modelling_client_key is None
        ):
            await self._knowledge.connected_apps.mark_delivery_failed(
                proposal.app_id, proposal.delegation_ref, "possible_duplicate"
            )
            return False
        if (
            settings is None
            or admission.state not in _DELIVERABLE
            or (proposal.route == "instance_correction" and not settings.correction_workflow)
        ):
            return False
        try:
            if proposal.route == "modelling":
                await self._propose_model_change(admission)
                return True
            answer = await self._answer_correction(proposal, settings)
        except DmwError as error:
            if error.code is ErrorCode.DEPENDENCY_UNAVAILABLE:
                return False
            _LOGGER.warning("A companion proposal could not be delivered: %s", error.code)
            await self._knowledge.connected_apps.mark_delivery_failed(
                proposal.app_id, proposal.delegation_ref, error.code.identifier
            )
            return False
        await self._knowledge.connected_apps.mark_delivered(
            proposal.app_id, proposal.delegation_ref, answer
        )
        return True

    async def _propose_model_change(self, admission: Admission) -> None:
        """Compose B and C's public ports; the durable opening claim is CP-12.5."""
        proposal = admission.proposal
        actor = await self._current_actor(proposal)
        project = await self._project_of(proposal)
        graphs = {quad.graph for quad in (*proposal.additions, *proposal.deletions)}
        iris = self._knowledge.iris
        prefix = iris.base.value + "/"
        if len(graphs) != 1 or not (graph := next(iter(graphs)).value).startswith(prefix):
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A model edit names no single module.")
        resolved = iris.resolve(graph.removeprefix(prefix))
        if not isinstance(resolved, ItemVersionIri) or resolved.segment or resolved.label:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A model graph is not an item version.")
        patch = PatchRdfItem(
            kind=ProjectItemKind.ONTOLOGY_MODULE,
            item_id=resolved.reference.item_id,
            based_on=resolved.reference.version,
            add_turtle=canonical_n_triples(proposal.additions).decode(),
            remove_turtle=canonical_n_triples(proposal.deletions).decode(),
        )
        label = next(
            (
                quad.object.lexical
                for quad in (*proposal.additions, *proposal.deletions)
                if quad.predicate == RDFS["label"] and isinstance(quad.object, Literal)
            ),
            (*proposal.additions, *proposal.deletions)[0].subject.value,
        )
        title = f"Data model change from ResearchSpace: {label}"
        evidence = (
            f"Page: {proposal.view or '(not supplied)'}\n"
            f"Base publication: {proposal.dataset_id}, version {proposal.publication_version}\n"
            f"{proposal.form.marker_graph}\n\n"
            f"Added statements (Turtle):\n```turtle\n{patch.add_turtle}```\n\n"
            f"Removed statements (Turtle):\n```turtle\n{patch.remove_turtle}```"
        )
        if admission.state is AdmissionState.RECORDED:
            content_version = await self._content.project_content.latest_version(project)
            loaded = await self._threads.starts.start(
                project_id=project,
                title=title,
                workflow=None,
                bindings=ThreadBindings(
                    content_version=str(content_version), corpus_version=None, subject=None
                ),
                settings=None,
                actor=actor,
                client_key=f"companion-modelling:{proposal.delegation_ref}",
            )
            entry = await self._threads.conversation.append_message(
                loaded.thread.thread_id,
                text=evidence,
                mentions=(),
                actor=actor,
                client_key=f"companion-model-evidence:{proposal.delegation_ref}",
            )
            origin = ThreadEntryRef(thread_id=loaded.thread.thread_id, entry_number=entry.number)
            await self._knowledge.connected_apps.mark_modelling_opening(
                proposal.app_id, proposal.delegation_ref, origin
            )
        else:
            if admission.modelling_entry_ref is None:
                raise DmwError(ErrorCode.INTERNAL_ERROR, "A model opening has no origin.")
            origin = ThreadEntryRef.parse(admission.modelling_entry_ref)
        change = await self._content.project_change_sets.propose_change_set(
            project_id=project,
            title=title,
            edits=(patch,),
            actor=actor,
            admit_pins=NO_LIBRARY_PINS,
            description=evidence,
            origin=ChangeSetOrigin((origin,)),
            client_key=admission.modelling_client_key,
        )
        await self._knowledge.connected_apps.mark_routed_to_modelling(
            proposal.app_id, proposal.delegation_ref, change.record.change_set_id
        )

    async def _answer_correction(
        self, proposal: CompanionProposal, settings: CompanionAppDataSettings
    ) -> ThreadEntryRef:
        """Fork the base result's Thread at the result and answer the correction step as the
        person who saved it. Their account and membership are checked again now."""
        actor = await self._current_actor(proposal)
        corrected = proposal.corrected_statements
        if corrected is None or len(proposal.base_results) != 1:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR, "An instance correction names no single base result."
            )
        base = ResultKey.parse(proposal.base_results[0].result_ref)
        facts = (await self._knowledge.extractions.view(base)).facts
        original = (
            (await self._knowledge.extractions.view(facts.source)).facts if base.revision else facts
        )
        instance = facts.instance_data
        if instance is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "An instance correction has no instance data.")
        review_base = CorrectionBase(
            result_ref=str(base),
            output=_instance_data_set(facts, instance.model, instance.statements),
        )
        # An agent's step_output is inside its turn. The completed turn exposes the
        # same result, with the original output entry retained for review provenance.
        at_entry = (
            original.generation.result_entry
            if original.generation.kind == "agent_turn"
            else base.entry_number
        )
        key = proposal.delegation_ref
        loaded = await self._threads.starts.fork(
            base.thread_id,
            project_id=ProjectId.parse(facts.project_id),
            at_entry=at_entry,
            title="Correct knowledge data",
            bindings=None,
            workflow=VersionRef.parse(settings.correction_workflow),
            continue_with_step=settings.correction_step,
            actor=actor,
            client_key=f"{_FORK_KEY_PREFIX}{key}",
            correction_base=review_base,
        )
        step = loaded.view.open_human_step
        if step is None:
            # Forks never run a step automatically. Explicitly request the configured
            # human review through C's normal port (no agent turn is needed).
            configured = loaded.outline.step(settings.correction_step) if loaded.outline else None
            if configured is not None and configured.kind == "human":
                await self._threads.conversation.request_turn(
                    loaded.thread.thread_id,
                    turn_kind=TurnKind.STEP,
                    step_key=settings.correction_step,
                    step=None,
                    input_entries={},
                    client_key=f"companion-review:{key}",
                    actor=actor,
                )
                loaded = (await self._threads.reads.overview(loaded.thread.thread_id)).loaded
                step = loaded.view.open_human_step
        if step is None or step.step_key != settings.correction_step:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The correction Thread does not wait for the correction step.",
                details={"step_key": settings.correction_step},
            )
        entry = await self._threads.conversation.record_human_input(
            loaded.thread.thread_id,
            answers_entry=step.request_entry,
            comment=None,
            choice=None,
            result=_instance_data_set(facts, corrected.model, corrected.statements),
            client_key=f"{_ANSWER_KEY_PREFIX}{key}",
            actor=actor,
        )
        return ThreadEntryRef(thread_id=loaded.thread.thread_id, entry_number=entry.number)

    async def _current_actor(self, proposal: CompanionProposal) -> UserId:
        binding = proposal.human_binding
        actor = await self._accounts.companion_identity.resolve_actor(
            CompanionAppId.parse(proposal.app_id), issuer=binding.issuer, subject=binding.subject
        )
        if str(actor.user.id) != binding.user_id:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "The proposal's person is no longer linked to this account.",
                details={"reason": "companion_actor_not_linked"},
            )
        principal = Principal(user_id=actor.user.id, account_role=actor.user.account_role)
        await self._accounts.access.require(
            principal,
            Action.PROPOSE_CHANGE,
            ProjectResource(await self._project_of(proposal)),
        )
        return actor.user.id

    async def _project_of(self, proposal: CompanionProposal) -> ProjectId:
        project_id, _, _ = await self._knowledge.connected_apps.publication_of(
            proposal.form.marker_graph
        )
        return project_id


def _instance_data_set(
    facts: ExtractionFacts, model: str, statements: Sequence[RecordedStatement]
) -> InstanceDataSet:
    """Module D's statements as module C's output, on the base result's document versions:
    a result anchored in several selected documents keeps all of them (W-15)."""
    return InstanceDataSet(
        output_kind="instance_data",
        document=facts.document,
        documents=facts.documents,
        model=model,
        statements=tuple(
            InstanceStatement(
                triples=statement.triples,
                evidence=tuple(
                    InstanceEvidence(
                        segment=span.segment, start=span.start, end=span.end, quote=span.quote
                    )
                    for span in statement.evidence
                ),
                note=statement.note,
                claim=statement.claim,
            )
            for statement in statements
        ),
    )


async def run_companion_deliveries(
    proposals: CompanionProposals, stop: asyncio.Event, *, interval_seconds: float = 30
) -> None:
    """Until `stop` is set, deliver admitted proposals that are still waiting (outbox)."""
    while not stop.is_set():
        try:
            await proposals.deliver_pending()
        except DmwError:
            _LOGGER.warning("Delivering companion proposals failed; trying again later.")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
