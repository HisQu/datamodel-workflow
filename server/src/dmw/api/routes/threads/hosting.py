"""HTTP routes of hosting a Thread: attach and detach a connector, close and reopen,
settings, Workflow actions, and host and fork offers (threads.md T-3, T-7, T-8, T-9).

Module C checks that the actor is the host where its rules say so; these routes check the
project permissions first. No `from __future__ import annotations`: FastAPI reads route
annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query

from dmw.accounts import Action, ProjectResource
from dmw.api.routes.accounts.dependencies import AUTHENTICATED_ROUTE_RESPONSES
from dmw.api.routes.content.dependencies import RequestLanguage
from dmw.api.routes.threads.bodies import (
    AcceptForkOfferBody,
    AcceptHostOfferBody,
    ApproveHostRequestBody,
    AttachBody,
    ChangeSettingsBody,
    ForkOfferRequestBody,
    HostOfferBody,
    HostOfferRequestBody,
    HostRequestBody,
    IncomingHostOfferBody,
    RenameBody,
    StartQuestionBody,
    StartRouteOptionsBody,
    ThreadBody,
    overview_body,
)
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, THREAD_WRITE_RESPONSES, Caller
from dmw.api.routes.threads.route_option_bodies import AutomaticHostBody, RouteOptionsBody
from dmw.api.routes.threads.workflow_action_bodies import (
    WorkflowActionBody,
    WorkflowSwitchBody,
    WorkflowSwitchOptionsBody,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, HostOfferId, ProjectId, ThreadId, UserId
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
        thread.thread_id,
        ConnectorId.parse(body.connector_id),
        caller.principal.user_id,
        settings=body.settings,
        expected_last_entry=body.expected_last_entry_number,
    )
    return await overview_body(caller, thread.thread_id)


@hosting_router.post(
    "/threads/{thread_id}/detach",
    summary="Save the Thread: no agent runs until it is live again (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def detach_connector(thread_id: str, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.PROPOSE_CHANGE)
    await caller.threads.hosting.detach(thread.thread_id, caller.principal.user_id)
    return await overview_body(caller, thread.thread_id)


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
    return await overview_body(caller, thread.thread_id)


@hosting_router.post(
    "/threads/{thread_id}/reopen",
    summary="Reopen a closed Thread as saved (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def reopen_thread(thread_id: str, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    await caller.threads.hosting.reopen(thread.thread_id, caller.principal.user_id)
    return await overview_body(caller, thread.thread_id)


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
    "/threads/{thread_id}/title",
    summary="Rename the Thread, conditional on the last entry seen (host only)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def rename_thread(thread_id: str, body: RenameBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    return await caller.threads.hosting.rename(
        thread.thread_id,
        title=body.title,
        expected_last_entry=body.expected_last_entry_number,
        actor=caller.principal.user_id,
    )


@hosting_router.post(
    "/threads/{thread_id}/workflow-actions",
    summary="Skip a step, leave or resume the Workflow, run it to a step, or start another "
    "Workflow on the Thread, fed by the outputs made so far (host only)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def workflow_action(thread_id: str, body: WorkflowActionBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    if body.event is WorkflowEventKind.STARTED:
        if body.workflow is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A Workflow starts on a Thread by its version.",
                details={"field": "workflow"},
            )
        return await caller.threads.switches.switch(
            thread.thread_id,
            workflow=VersionRef.parse(body.workflow),
            carried=body.carried_choices(),
            values=body.input_values or {},
            expected_last_entry=body.expected_last_entry_number,
            actor=caller.principal.user_id,
        )
    if body.carried:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Only a Workflow started on the Thread carries outputs.",
            details={"field": "carried"},
        )
    return await caller.threads.hosting.workflow_action(
        thread.thread_id,
        event=body.event,
        step_key=body.step_key,
        input_values=body.input_values,
        expected_last_entry=body.expected_last_entry_number,
        actor=caller.principal.user_id,
    )


@hosting_router.post(
    "/threads/{thread_id}/workflow-switch",
    summary="What the Thread's steps made so far and the Workflows that can start on it with "
    "those outputs, each with what it carries and what it still misses; or the one named "
    "(F126); writes nothing",
    responses=THREAD_RESPONSES,
)
async def read_workflow_switch(
    thread_id: str, body: WorkflowSwitchBody, caller: Caller, language: RequestLanguage
) -> WorkflowSwitchOptionsBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    options = await caller.threads.switches.options(
        thread.thread_id,
        workflow=None if body.workflow is None else VersionRef.parse(body.workflow),
        carried=body.carried_choices(),
        values=body.input_values,
    )
    return WorkflowSwitchOptionsBody.of(options, language)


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
    "/threads/{thread_id}/host-requests",
    summary="Ask the host for their role, to run the Thread on your connector (Take over)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def request_host(thread_id: str, body: HostRequestBody, caller: Caller) -> HostOfferBody:
    # The asker's right to host is checked when they ask (Q-42 option (a)).
    thread = await caller.thread(ThreadId.parse(thread_id), Action.PROPOSE_CHANGE)
    request = await caller.threads.offers.request_host(
        thread.thread_id,
        connector_id=ConnectorId.parse(body.connector_id),
        settings=body.settings,
        actor=caller.principal.user_id,
    )
    return HostOfferBody.of(request, caller.accounts.clock.now())


@hosting_router.get(
    "/threads/{thread_id}/host-offers",
    summary="Your open host offers and requests in this Thread, to withdraw one",
    responses=THREAD_RESPONSES,
)
async def list_thread_host_offers(thread_id: str, caller: Caller) -> list[HostOfferBody]:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    offers = await caller.threads.offers.open_offers_of_thread(
        thread.thread_id, caller.principal.user_id
    )
    now = caller.accounts.clock.now()
    return [HostOfferBody.of(offer, now) for offer in offers]


@hosting_router.get(
    "/host-offers",
    summary="Host offers made to you, and requests for your role, still open, oldest first",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_incoming_host_offers(caller: Caller) -> list[IncomingHostOfferBody]:
    """Offers in projects you can no longer read are left out (Q-60)."""
    open_offers = await caller.threads.offers.open_offers_to(caller.principal.user_id)
    readable: dict[ProjectId, bool] = {}
    for open_offer in open_offers:
        project_id = open_offer.thread.project_id
        if project_id not in readable:
            readable[project_id] = await caller.accounts.access.can(
                caller.principal, Action.READ_PROJECT, ProjectResource(project_id)
            )
    shown = [offer for offer in open_offers if readable[offer.thread.project_id]]
    found = await caller.accounts.users.display_names(
        {UserId(user) for offer in shown for user in (offer.offer.from_user, offer.offer.to_user)}
    )
    names = {str(user): name for user, name in found.items()}
    now = caller.accounts.clock.now()
    return [IncomingHostOfferBody.of_open(offer, names, now) for offer in shown]


@hosting_router.get(
    "/threads/{thread_id}/route-options",
    summary="The routes your connector offers, and which turns of this Thread each can run",
    responses=THREAD_RESPONSES,
)
async def list_route_options(
    thread_id: str,
    connector_id: Annotated[str, Query()],
    caller: Caller,
    step_key: Annotated[str | None, Query(max_length=200)] = None,
) -> RouteOptionsBody:
    """For choosing the Thread's default route before it goes live (Q-63), or one agent
    step's own route with `step_key` (F106): every capability with the source of its value,
    and per turn how each requirement was decided and what is missing or unknown
    (capabilities.md CAP-3)."""
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    connector = ConnectorId.parse(connector_id)
    listing = await caller.threads.route_options.for_thread(
        thread.thread_id, connector, caller.principal.user_id, step_key=step_key
    )
    return RouteOptionsBody.of(listing, caller.threads.route_options.vocabulary)


@hosting_router.post(
    "/projects/{project_id}/route-options",
    summary="The routes your connector offers for a start of a Workflow, before the Thread exists",
    responses=THREAD_RESPONSES,
)
async def list_start_route_options(
    project_id: str, body: StartRouteOptionsBody, caller: Caller
) -> RouteOptionsBody:
    """F106, TR-A2-04: the same check as a Thread's route options, for the Workflow a start
    would follow at the content version it would bind, so the LLMs are chosen before the
    first agent step can run. Writes nothing."""
    workflow = await _checked_start(project_id, body, caller)
    defaults = caller.threads.starts.default_settings()
    settings = (
        defaults
        if body.routes is None
        else defaults.model_copy(
            update={"route": body.routes.route, "step_routes": dict(body.routes.step_routes)}
        )
    )
    listing = await caller.threads.route_options.for_start(
        workflow=workflow,
        content_version=body.content_version,
        settings=settings,
        connector_id=None if body.connector_id is None else ConnectorId.parse(body.connector_id),
        actor=caller.principal.user_id,
        step_key=body.step_key,
    )
    return RouteOptionsBody.of(listing, caller.threads.route_options.vocabulary)


@hosting_router.post(
    "/projects/{project_id}/automatic-host",
    summary="Where a start of a Workflow would run for you without asking, or null when you choose",
    responses=THREAD_RESPONSES,
)
async def read_start_automatic_host(
    project_id: str, body: StartQuestionBody, caller: Caller
) -> AutomaticHostBody | None:
    """F106, TR-A2-04: the choice automatic hosting would make for the Thread, made before it
    exists, so the start form begins from it instead of a choice of its own. Writes nothing."""
    workflow = await _checked_start(project_id, body, caller)
    host = await caller.threads.automatic_hosting.for_start(
        workflow=workflow,
        content_version=body.content_version,
        settings=caller.threads.starts.default_settings(),
        actor=caller.principal.user_id,
    )
    return None if host is None else AutomaticHostBody.of(host)


async def _checked_start(project_id: str, body: StartQuestionBody, caller: Caller) -> VersionRef:
    """The Workflow of a start not made yet, once the caller may read the project and what the
    start names is the project's own, as a start checks it (security review M-3)."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    workflow = VersionRef.parse(body.workflow)
    await caller.threads.starts.check_content_version(project, body.content_version)
    await caller.threads.starts.check_references(project, workflow)
    return workflow


@hosting_router.get(
    "/threads/{thread_id}/automatic-host",
    summary="Where this Thread would run for you without asking, or null when you choose",
    responses=THREAD_RESPONSES,
)
async def read_automatic_host(
    thread_id: str,
    caller: Caller,
    connector_id: Annotated[str | None, Query()] = None,
) -> AutomaticHostBody | None:
    """F55, decided by the server alone (BA12-02): on the connector and route you last ran a
    Thread on, else on your only ready one, when it runs every turn the Thread asks for. A
    route the Thread already has, such as its start's (F106), is kept; `connector_id`: run on
    that connector of yours, the one its start chose."""
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    host = await caller.threads.automatic_hosting.for_actor(
        thread.thread_id,
        caller.principal.user_id,
        None if connector_id is None else ConnectorId.parse(connector_id),
    )
    return None if host is None else AutomaticHostBody.of(host)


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
        settings=body.settings,
    )
    return await overview_body(caller, loaded.thread.thread_id)


@hosting_router.post(
    "/host-offers/{offer_id}/approve",
    summary="Approve a request for your host role: the asker takes it over (host only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def approve_host_request(
    offer_id: str, body: ApproveHostRequestBody, caller: Caller
) -> ThreadBody:
    offer_key = HostOfferId.parse(offer_id)
    offer = await caller.threads.offers.offer_for(offer_key, caller.principal.user_id)
    await caller.thread(ThreadId(offer.thread_id), Action.READ_PROJECT)
    loaded = await caller.threads.offers.approve(
        offer_key,
        expected_last_entry=body.expected_last_entry_number,
        actor=caller.principal.user_id,
    )
    return await overview_body(caller, loaded.thread.thread_id)


@hosting_router.post(
    "/host-offers/{offer_id}/decline",
    summary="Decline the host role offered to you, or a request for your role",
    responses=THREAD_WRITE_RESPONSES,
)
async def decline_host_offer(offer_id: str, caller: Caller) -> HostOfferBody:
    offer = await caller.threads.offers.decline(
        HostOfferId.parse(offer_id), caller.principal.user_id
    )
    return HostOfferBody.of(offer, caller.accounts.clock.now())


@hosting_router.post(
    "/host-offers/{offer_id}/withdraw",
    summary="Withdraw your host offer or your request for the host role",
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
    return await overview_body(caller, loaded.thread.thread_id)
