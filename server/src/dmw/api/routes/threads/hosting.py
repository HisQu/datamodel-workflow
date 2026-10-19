"""HTTP routes of hosting a Thread: attach and detach a connector, close and reopen,
settings, Workflow actions, and host and fork offers (threads.md T-3, T-7, T-8, T-9).

Module C checks that the actor is the host where its rules say so; these routes check the
project permissions first. No `from __future__ import annotations`: FastAPI reads route
annotations at runtime.
"""

from http import HTTPStatus

from fastapi import APIRouter

from dmw.accounts import Action
from dmw.api.routes.threads.bodies import (
    AcceptForkOfferBody,
    AcceptHostOfferBody,
    AttachBody,
    ChangeSettingsBody,
    ForkOfferRequestBody,
    HostOfferBody,
    HostOfferRequestBody,
    ThreadBody,
    WorkflowActionBody,
)
from dmw.api.routes.threads.dependencies import THREAD_WRITE_RESPONSES, Caller
from dmw.kernel.ids import ConnectorId, HostOfferId, ThreadId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads import ThreadEntry, WorkflowEventKind

hosting_router = APIRouter(tags=["threads"])


@hosting_router.post(
    "/threads/{thread_id}/attach",
    summary="Make the Thread live on one of your online connectors (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def attach_connector(thread_id: str, body: AttachBody, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.PROPOSE_CHANGE)
    await caller.threads.hosting.attach(
        thread.thread_id, ConnectorId.parse(body.connector_id), caller.principal.user_id
    )
    return ThreadBody.of(await caller.threads.reads.overview(thread.thread_id))


@hosting_router.post(
    "/threads/{thread_id}/detach",
    summary="Save the Thread: no agent runs until it is live again (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def detach_connector(thread_id: str, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.PROPOSE_CHANGE)
    await caller.threads.hosting.detach(thread.thread_id, caller.principal.user_id)
    return ThreadBody.of(await caller.threads.reads.overview(thread.thread_id))


@hosting_router.post(
    "/threads/{thread_id}/close",
    summary="Close the Thread: read-only, forks still work (host or project administrator)",
    responses=THREAD_WRITE_RESPONSES,
)
async def close_thread(thread_id: str, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    await caller.threads.hosting.close(
        thread.thread_id,
        caller.principal.user_id,
        actor_administers_project=await caller.administers(thread.project_id),
    )
    return ThreadBody.of(await caller.threads.reads.overview(thread.thread_id))


@hosting_router.post(
    "/threads/{thread_id}/reopen",
    summary="Reopen a closed Thread as saved (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def reopen_thread(thread_id: str, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    await caller.threads.hosting.reopen(thread.thread_id, caller.principal.user_id)
    return ThreadBody.of(await caller.threads.reads.overview(thread.thread_id))


@hosting_router.patch(
    "/threads/{thread_id}/settings",
    summary="Replace settings and bindings, conditional on the last entry seen (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def change_settings(thread_id: str, body: ChangeSettingsBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    return await caller.threads.hosting.change_settings(
        thread.thread_id,
        expected_last_entry=body.expected_last_entry_number,
        settings=body.settings,
        bindings=body.bindings,
        actor=caller.principal.user_id,
    )


@hosting_router.post(
    "/threads/{thread_id}/workflow-actions",
    summary="Skip a step, leave or resume the Workflow, or attach one (host only)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def workflow_action(thread_id: str, body: WorkflowActionBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    return await caller.threads.hosting.workflow_action(
        thread.thread_id,
        event=WorkflowEventKind(body.event),
        step_key=body.step_key,
        workflow=VersionRef.parse(body.workflow) if body.workflow is not None else None,
        expected_last_entry=body.expected_last_entry_number,
        actor=caller.principal.user_id,
    )


@hosting_router.post(
    "/threads/{thread_id}/host-offers",
    summary="Offer the host role to a participant (host only)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def offer_host(thread_id: str, body: HostOfferRequestBody, caller: Caller) -> HostOfferBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    offer = await caller.threads.offers.offer_host(
        thread.thread_id, UserId.parse(body.to_user), caller.principal.user_id
    )
    return HostOfferBody.of(offer, caller.accounts.clock.now())


@hosting_router.post(
    "/host-offers/{offer_id}/accept",
    summary="Accept the host role with one of your online connectors",
    responses=THREAD_WRITE_RESPONSES,
)
async def accept_host_offer(offer_id: str, body: AcceptHostOfferBody, caller: Caller) -> ThreadBody:
    offer_key = HostOfferId.parse(offer_id)
    offer = await caller.threads.offers.offer_for(offer_key, caller.principal.user_id)
    # The recipient's right to host is checked here, when they accept (Q-42 option (a)).
    await caller.thread(ThreadId(offer.thread_id), Action.PROPOSE_CHANGE)
    loaded = await caller.threads.offers.accept(
        offer_key,
        connector_id=ConnectorId.parse(body.connector_id),
        expected_last_entry=body.expected_last_entry_number,
        actor=caller.principal.user_id,
    )
    return ThreadBody.of(await caller.threads.reads.overview(loaded.thread.thread_id))


@hosting_router.post(
    "/host-offers/{offer_id}/decline",
    summary="Decline the host role",
    responses=THREAD_WRITE_RESPONSES,
)
async def decline_host_offer(offer_id: str, caller: Caller) -> HostOfferBody:
    offer = await caller.threads.offers.decline(
        HostOfferId.parse(offer_id), caller.principal.user_id
    )
    return HostOfferBody.of(offer, caller.accounts.clock.now())


@hosting_router.post(
    "/host-offers/{offer_id}/withdraw",
    summary="Withdraw your host offer",
    responses=THREAD_WRITE_RESPONSES,
)
async def withdraw_host_offer(offer_id: str, caller: Caller) -> HostOfferBody:
    offer = await caller.threads.offers.withdraw(
        HostOfferId.parse(offer_id), caller.principal.user_id
    )
    return HostOfferBody.of(offer, caller.accounts.clock.now())


@hosting_router.post(
    "/threads/{thread_id}/fork-offers",
    summary="Offer a participant to fork at an entry (host only)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def offer_fork(thread_id: str, body: ForkOfferRequestBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    return await caller.threads.offers.offer_fork(
        thread.thread_id,
        to_user=UserId.parse(body.to_user),
        at_entry=body.at_entry,
        actor=caller.principal.user_id,
    )


@hosting_router.post(
    "/threads/{thread_id}/fork-offers/{offer_entry}/accept",
    summary="Fork at an entry offered to you, in one action",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def accept_fork_offer(
    thread_id: str, offer_entry: int, body: AcceptForkOfferBody, caller: Caller
) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.PROPOSE_CHANGE)
    loaded = await caller.threads.offers.accept_fork_offer(
        thread.thread_id,
        offer_entry=offer_entry,
        title=body.title,
        actor=caller.principal.user_id,
        client_key=body.client_request_id,
    )
    return ThreadBody.of(await caller.threads.reads.overview(loaded.thread.thread_id))
