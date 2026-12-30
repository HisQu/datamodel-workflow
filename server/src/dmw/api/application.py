"""The FastAPI application factory and the composition root of the modules."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from importlib.metadata import version
from typing import TYPE_CHECKING, Final

from fastapi import FastAPI

from dmw.accounts import ItemKindName, SystemClock, build_accounts_module
from dmw.api.companion_proposals import CompanionProposals, run_companion_deliveries
from dmw.api.companion_revocations import run_companion_revocation_retries
from dmw.api.composition.review_authority import ReviewAuthority
from dmw.api.content_ports import AccountsProjectCurators, AccountsUpstreamCredentials
from dmw.api.dmw_library import (
    PublishedDmwLibrary,
    RequiredDmwLibrary,
    installing_dmw_library,
)
from dmw.api.git_access import AccountsGitAccess
from dmw.api.health import health_router
from dmw.api.knowledge_impact import KnowledgeImpact
from dmw.api.large_batch_rule import AccountsLargeBatchRule
from dmw.api.mcp.endpoint import mcp_router
from dmw.api.paths import API_PATH_PREFIX, IRI_RESOLVER_PATH, api_path
from dmw.api.problem_responses import (
    problem_response_documentation,
    register_framework_error_handlers,
)
from dmw.api.recorded_results import KnowledgeRecordedResults
from dmw.api.release_sources import ContentReleaseSources
from dmw.api.request_body import remove_staged_uploads
from dmw.api.request_context import RequestContextMiddleware
from dmw.api.researchspace_rules import connect_publishing_rules
from dmw.api.resources import ApplicationResources
from dmw.api.routes.accounts import ACCOUNTS_ROUTERS
from dmw.api.routes.companion_apps import companion_apps_router
from dmw.api.routes.connectors import CONNECTORS_ROUTERS
from dmw.api.routes.connectors.file_sets import file_set_router
from dmw.api.routes.connectors.releases import (
    connector_install_router,
    connector_releases_router,
)
from dmw.api.routes.connectors.tool_uploads import tool_upload_router
from dmw.api.routes.content import CONTENT_ROUTERS
from dmw.api.routes.data import DATA_ROUTERS, identifiers_router
from dmw.api.routes.git import git_router
from dmw.api.routes.process_authoring import PROCESS_AUTHORING_ROUTERS
from dmw.api.routes.server_build import BUILD_FILE, server_build_router
from dmw.api.routes.server_keys import SERVER_KEYS_ROUTERS
from dmw.api.routes.threads import THREADS_ROUTERS
from dmw.api.security_headers import SecurityHeadersMiddleware
from dmw.api.server_keys_ports import AccountsServerHostAccounts
from dmw.api.threads_people import AccountsPeoplePermissions, AccountsRunPermissions
from dmw.api.threads_ports import (
    AccountsAutoSettlePolicies,
    AccountsChangeSetCuration,
    AccountsConnectorIdentity,
    AccountsLibraryPinPermission,
    AccountsMemoryPermissions,
    AccountsParticipantDirectory,
    AccountsProjectReaders,
    AccountsReasoningLevels,
    AccountsRemovedProjects,
    AccountsResultCuration,
    AccountsSessionTokens,
    AccountsToolUploadTokens,
    GitHubDraftPullRequests,
    KnowledgeDataReleases,
)
from dmw.api.upstream_follows import run_upstream_follows_in_background
from dmw.api.workspace_notifier import WorkspaceNotifier, run_workspace_sweeps
from dmw.content import build_content_module
from dmw.content.public.project import CURATABLE_ITEM_KINDS
from dmw.data import DATA_CURATABLE_ITEM_KINDS, open_data_module
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.secret_vault import open_vault
from dmw.kernel.structured_logging import log_fields
from dmw.threads import (
    ThreadsQuoteAnchoring,
    ThreadsStepCatalogue,
    build_server_keys,
    build_threads_module,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from dmw.api.dmw_library import DmwLibrarySeed
    from dmw.content import ContentModule
    from dmw.content.public.git_host import MirrorJobs
    from dmw.data import KnowledgeData
    from dmw.kernel.config import DmwSettings
    from dmw.threads import ThreadsModule

API_TITLE: Final = "DMW server"
DISTRIBUTION_NAME: Final = "dmw"
MAINTENANCE_INTERVAL_SECONDS: Final = 2.0
"""How often the connector hub sweeps (grace, orphans, re-sends, queued turns), built-in
turns whose lease ran out are taken over, and batch runs pause, resume and start items."""
EMAIL_SHUTDOWN_GRACE_SECONDS: Final = 5.0
"""How long shutdown waits for mails still being sent."""
SEARCH_SHUTDOWN_GRACE_SECONDS: Final = 1.0
"""How long shutdown lets a search preparation run before stopping it, which leaves its
version unprepared, never half-prepared; the next start prepares it again."""
UNPURGED_PROJECT_DATA: Final = ("Threads", "content", "knowledge data")
"""What modules C, B and D hold for a project with no purger yet (F121): a purge refuses
while any is listed, so a deleted project stays restorable. The list only shrinks."""

_logger: Final = logging.getLogger(__name__)


async def run_threads_in_background(
    threads: ThreadsModule, knowledge: KnowledgeData, stop: asyncio.Event
) -> None:
    """Recover once MongoDB answers (knowledge data's open exports, then Threads), then
    sweep until `stop` is set. A failure is logged and tried again next round, and holds up no
    other step; the server stays up while MongoDB is down. Work in progress ends normally on
    stop, so no database operation is cut off."""

    async def recover() -> None:
        await knowledge.recover()
        await threads.recover()

    sweeps = (
        threads.maintenance.sweep,
        threads.runner.take_over_server_turns,
        threads.review_outcomes.sweep,
        threads.batches.scheduler.sweep,
        threads.source_updates.sweep,
        threads.maintained_rebuilds.sweep,
        threads.auto_settle.settle_inactive,
    )
    recovered = False
    # The first round waits one interval, so the server is up before it touches MongoDB.
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(stop.wait(), timeout=MAINTENANCE_INTERVAL_SECONDS)
    while not stop.is_set():
        recovered = recovered or await _completed(recover)
        for sweep in sweeps:
            if recovered and not stop.is_set():
                await _completed(sweep)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=MAINTENANCE_INTERVAL_SECONDS)


async def _completed(step: Callable[[], Awaitable[None]]) -> bool:
    """Whether a step of the Threads background work ended; its failure is logged."""
    try:
        await step()
    except DmwError as error:
        _logger.warning(
            "Threads background work failed; trying again",
            extra=log_fields(step=step.__qualname__, error_code=error.code.identifier),
        )
    except Exception:
        _logger.exception(
            "Threads background work failed unexpectedly; trying again",
            extra=log_fields(step=step.__qualname__),
        )
    else:
        return True
    return False


async def prepare_search_in_background(content: ContentModule, stop: asyncio.Event) -> None:
    """Once MongoDB answers, request the search of every corpus's latest version (D-16;
    `version_preparation.py`), so nobody's search waits for an index after a start or a
    deploy. Tried again until it is requested or `stop` is set; the preparations themselves
    run in the content module's background work."""
    while not stop.is_set():
        try:
            await content.search_preparation.request_latest()
        except DmwError as error:
            _logger.warning(
                "The corpora's search was not requested; trying again",
                extra=log_fields(error_code=error.code.identifier),
            )
        else:
            return
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=MAINTENANCE_INTERVAL_SECONDS)


async def run_mirrors_in_background(
    jobs: MirrorJobs, stop: asyncio.Event, *, interval_seconds: float
) -> None:
    """Run the mirror fetch jobs until `stop` is set: a queued one at once, and the mirrors
    whose interval has passed every `interval_seconds`. A failed fetch is recorded by its
    job and tried again when due."""
    while not stop.is_set():
        try:
            await jobs.run_due()
        except Exception:
            _logger.exception("Mirror fetching failed unexpectedly; trying again")
        await jobs.wait_for_ask(stop, interval_seconds)


def create_app(  # noqa: PLR0915 - the composition root wires every module and task here
    settings: DmwSettings, *, dmw_library: DmwLibrarySeed | None = None
) -> FastAPI:
    """Build the application. Resources are opened by its lifespan, not here. With
    `dmw_library`, the library this release ships, every start installs it and keeps it
    pinned in every project (ADR-0037). Launchers build it with
    `dmw.entry_point.build_application`, which gives it; tests mostly do not."""

    @asynccontextmanager
    async def lifespan(_application: FastAPI) -> AsyncIterator[dict[str, ApplicationResources]]:
        clock = SystemClock()
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            # The check engine's threads and the knowledge store run until shutdown
            # (docs/components/checks.md, knowledge-data.md K-6).
            open_data_module(
                settings.data,
                connection,
                now=clock.now,
                store_directory=settings.data.knowledge.store_directory,
            ) as data,
        ):
            events = EventBus()
            # One vault for every module that seals secrets (dmw.kernel.secret_vault).
            vault = open_vault(settings.vault)
            # One for both modules: each sees the bytes the other's writes are promised.
            data_volume = DataVolume.of(settings.content)
            accounts = build_accounts_module(
                connection,
                settings.accounts,
                vault=vault.vault,
                data_volume=data_volume,
                connector_hub=settings.threads.connector_hub,
                clock=clock,
                events=events,
                curatable_item_kinds=frozenset(
                    ItemKindName(kind)
                    for kind in (*CURATABLE_ITEM_KINDS, *DATA_CURATABLE_ITEM_KINDS)
                ),
            )
            # Module D's check engine reaches B through the kernel's check contract (§4.3).
            content = build_content_module(
                settings.content,
                connection,
                data_volume=data_volume,
                check_engine=data.check_engine,
                step_catalogue=ThreadsStepCatalogue(),
                iri_base=settings.data.identifiers.iri_base,
                project_curators=AccountsProjectCurators(accounts),
                events=events,
                upstream_credentials=AccountsUpstreamCredentials(accounts),
                required_libraries=RequiredDmwLibrary(accounts),
                # The search's attached-data filters count D's results (F88).
                recorded_results=KnowledgeRecordedResults(data.knowledge),
                # A data model's readiness anchors its examples' quotes as C does (ADR-0045).
                quote_anchoring=ThreadsQuoteAnchoring(),
            )
            # Releases carry the model and source graphs B holds (knowledge-data.md K-10).
            data.knowledge.release_sources.attach(ContentReleaseSources(content))
            # Upload bodies a stopped server was still receiving (content.md D-18).
            remove_staged_uploads(content.source_imports.disk)
            # Whether a project publishes to ResearchSpace is module A's rule (K-13).
            connect_publishing_rules(accounts, data.knowledge, events)
            # Each module erases what it holds at a project's purge, through its own purger.
            accounts.project_lifecycle.attach_purgers([], unpurged=UNPURGED_PROJECT_DATA)
            knowledge_impact = KnowledgeImpact(data.knowledge, content)
            content.impact.add_source(knowledge_impact)
            content.impact.add_term_source(knowledge_impact)
            # Who may decide or merge a change set: one answer for the routes and C (SC-2).
            review_authority = ReviewAuthority(accounts, content)
            session_tokens = AccountsSessionTokens(
                accounts,
                lifetime=timedelta(minutes=settings.threads.mcp_endpoint.token_lifetime_minutes),
            )
            threads = build_threads_module(
                connection,
                settings.threads,
                content=content,
                events=events,
                run_results=data.knowledge.result_erasure,
                identity=AccountsConnectorIdentity(accounts),
                tokens=session_tokens,
                upload_tokens=AccountsToolUploadTokens(
                    accounts,
                    lifetime=timedelta(
                        seconds=settings.threads.tools.upload_token_lifetime_seconds
                    ),
                ),
                participants=AccountsParticipantDirectory(accounts),
                memory_permissions=AccountsMemoryPermissions(accounts),
                reasoning_levels=AccountsReasoningLevels(accounts),
                library_pin_permission=AccountsLibraryPinPermission(accounts),
                change_set_curation=AccountsChangeSetCuration(accounts, review_authority),
                result_curation=AccountsResultCuration(accounts),
                people_permissions=AccountsPeoplePermissions(accounts, review_authority),
                auto_settle=AccountsAutoSettlePolicies(accounts),
                # A deleted project's batches and source updates start nothing (F121).
                removed_projects=AccountsRemovedProjects(accounts),
                project_readers=AccountsProjectReaders(accounts),
                # The release Workflow's built-in steps act through D, as A permits (K-12).
                releases=KnowledgeDataReleases(data.knowledge),
                run_permissions=AccountsRunPermissions(accounts),
                # An ontology release's publish step and a change proposed upstream write
                # through A's GitHub App (V14, M6).
                draft_pull_requests=(
                    GitHubDraftPullRequests(writer)
                    if (writer := accounts.external_connections.repository_writer) is not None
                    else None
                ),
                # Module C hands Thread outputs that are data to D (K-2).
                knowledge=data.knowledge.extractions,
                # Tool steps read D's accepted instance data (`accepted_instance_data@1`).
                accepted_instance_data=data.knowledge.accepted_data,
                now=clock.now,
                server_version=version(DISTRIBUTION_NAME),
            )
            # A project's rule says which batches need their pins first (R10).
            threads.batches.large_batches.attach(AccountsLargeBatchRule(accounts))
            # Server hosts run turns on administrator-held keys for the people each
            # project's rule names (ADR-0023, MA-C4).
            server_keys = build_server_keys(
                connection,
                settings.threads.server_keys,
                vault=vault,
                threads=threads,
                accounts=AccountsServerHostAccounts(accounts),
                users=accounts.server_key_users,
                server_version=version(DISTRIBUTION_NAME),
                now=clock.now,
            )
            git_access = AccountsGitAccess(
                accounts,
                lifetime=timedelta(hours=settings.content.hosting.token_lifetime_hours),
            )
            workspace_notifier = WorkspaceNotifier(
                channel=threads.connector_hub,
                content=content,
                accounts=accounts,
                access=git_access,
            )
            companion_proposals = CompanionProposals(
                accounts=accounts,
                content=content,
                knowledge=data.knowledge,
                threads=threads,
                apps=settings.data.companion_apps,
                now=clock.now,
            )
            stop = asyncio.Event()
            background = asyncio.create_task(
                run_threads_in_background(threads, data.knowledge, stop)
            )
            searches = asyncio.create_task(prepare_search_in_background(content, stop))
            hosts = asyncio.create_task(server_keys.run(stop))
            revocations = asyncio.create_task(run_companion_revocation_retries(accounts, stop))
            deliveries = asyncio.create_task(run_companion_deliveries(companion_proposals, stop))
            workspaces = asyncio.create_task(run_workspace_sweeps(workspace_notifier, stop))
            mirrors = asyncio.create_task(
                run_mirrors_in_background(
                    content.mirror_jobs,
                    stop,
                    interval_seconds=settings.content.hosting.mirror_check_interval_seconds,
                )
            )
            upstreams = asyncio.create_task(
                run_upstream_follows_in_background(
                    accounts,
                    content,
                    stop,
                    interval_seconds=settings.content.hosting.upstream_follow_interval_seconds,
                )
            )
            resources = ApplicationResources(
                database_connection=connection,
                accounts=accounts,
                content=content,
                threads=threads,
                knowledge=data.knowledge,
                session_tokens=session_tokens,
                review_authority=review_authority,
                server_keys=server_keys,
                git_access=git_access,
                workspace_notifier=workspace_notifier,
                companion_proposals=companion_proposals,
                dmw_library=PublishedDmwLibrary(),
            )
            try:
                # The DMW library stops loading first, while every module still serves it.
                async with installing_dmw_library(_application, resources, dmw_library) as state:
                    yield state
            finally:
                stop.set()
                await background
                await searches
                await hosts
                await revocations
                await deliveries
                await workspaces
                await mirrors
                await upstreams
                await server_keys.close()
                await threads.shut_down()
                # Last of the content work: what requests a version (a start, an import, a
                # merged change set) has stopped. A preparation cut here is left unprepared,
                # never half-prepared (`until_prepared`), and is prepared at the next start.
                await content.search_preparation.until_prepared(SEARCH_SHUTDOWN_GRACE_SECONDS)
                await accounts.email_outbox.wait_until_sent(EMAIL_SHUTDOWN_GRACE_SECONDS)

    documentation = settings.server.api_documentation
    documentation_pages = (api_path("/docs"), api_path("/redoc"), api_path("/docs/oauth2-redirect"))
    application = FastAPI(
        title=API_TITLE,
        version=version(DISTRIBUTION_NAME),
        lifespan=lifespan,
        responses={500: problem_response_documentation("Unexpected server error.")},
        # The interactive docs and the schema, only where configured (security review L-1).
        # `dmw-export-openapi` writes the schema without them.
        docs_url=documentation_pages[0] if documentation else None,
        redoc_url=documentation_pages[1] if documentation else None,
        swagger_ui_oauth2_redirect_url=documentation_pages[2] if documentation else None,
        openapi_url=api_path("/openapi.json") if documentation else None,
    )
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        SecurityHeadersMiddleware,
        documentation_pages=documentation_pages if documentation else (),
    )
    register_framework_error_handlers(application)
    for router in (
        health_router,
        # Which deploy runs (F160): the archive's commit and this start, for the help menu.
        server_build_router(BUILD_FILE, started_at=SystemClock().now()),
        *ACCOUNTS_ROUTERS,
        *CONTENT_ROUTERS,
        *PROCESS_AUTHORING_ROUTERS,
        *CONNECTORS_ROUTERS,
        # The connector's release channel (O-5): the tray's update manifest and the downloads.
        connector_releases_router(settings.threads.connector_hub),
        *THREADS_ROUTERS,
        *DATA_ROUTERS,
        *SERVER_KEYS_ROUTERS,
        companion_apps_router,
    ):
        application.include_router(router, prefix=API_PATH_PREFIX)
    # The IRI resolver keeps its own path, whatever the public IRI base is (ADR-0012).
    application.include_router(identifiers_router(), prefix=IRI_RESOLVER_PATH)
    # Its path is configured in full (default `/api/mcp`), because module C hands the URL
    # to agents.
    application.include_router(mcp_router(settings.threads.mcp_endpoint.path))
    # Configured in full too: module C hands the upload URL to connectors (P-7).
    application.include_router(tool_upload_router(settings.threads.tools.upload_path))
    application.include_router(file_set_router(settings.threads.tools.upload_path))
    # DMW's Git host, at /git/<collection id>.git (ADR-0022); Git clients cannot use /api.
    application.include_router(git_router(settings.content.hosting))
    # The connector's install script for Linux and macOS, at /connector/install.sh: a shell
    # line people copy, so the release channel holds this one path outside /api.
    application.include_router(connector_install_router(settings.threads.connector_hub))
    return application
