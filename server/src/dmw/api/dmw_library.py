"""The DMW library, part of DMW itself (ADR-0037): installed at every start, pinned by
every project; its first pin into a project with items and every newer version are applied
with the release that ships them (D2 and D3 as amended on 2 Nov, F144). Module A names the
installation and its project "DMW", admits the pins as the installation and gives its
standing to merge; module B writes them (`LibraryUpdates`).

- `installing_dmw_library` runs `install_dmw_library` once per start, in the background,
  so the server serves from the start: it finds or adopts the DMW project, has the shipped
  library loaded into it through the API, starts it at the end of its first load (so it
  reads 1.0.0, MA-C7), moves every project to the DMW process ontology
  this release ships (`upgrade_every_project`, V21; the installation's standing to merge
  each system change is `installation_standing`, which the project's rules may withhold),
  then reconciles every project
  (`keep_every_project_pinning`) and moves the source connections on earlier versions of its
  import Workflows (`repin_import_connections`, temporary).
- `start_new_project` gives a project just created the library, with its starters, once
  this start's load has published it (`PublishedDmwLibrary`): never a version still loading.
  Only a project whose creator asked for it gets it (`Project.starts_with_dmw_library`): a
  seed's project starts empty, for its own bindings, and `start_with_own_content` starts it
  once they are loaded. Both are module B's one project start (`ProjectStartService`).
- `RequiredDmwLibrary` tells module B which library no project may unpin.
- `project_basis` reads what a project inherits as its DMW basis, from module B's pins: the
  projects overview shows it (F63, H-09, BA11-05).

Which project is DMW's own is module A's stored fact (`dmw_project`), known from a start's
first request; `PublishedDmwLibrary` says only how far this start's load has come.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, Literal, Protocol, final

from dmw.accounts import Action, ProjectResource
from dmw.api.in_process import InProcessApi
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.content.public.process import CoreOrigin
from dmw.content.public.reviews import no_author
from dmw.content.public.services import SystemMergeStanding, repin_import_connections
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping, Sequence

    from starlette.types import ASGIApp

    from dmw.accounts import AccountsModule, Principal
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemLocation
    from dmw.content.public.services import PinAdmission
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef

_logger: Final = logging.getLogger(__name__)

type DmwLibraryState = Literal["loading", "installed", "failed"]


class DmwLibrarySeed(Protocol):
    """The DMW library this release ships, as the composition root gives it."""

    @property
    def declaring_item(self) -> ItemId:
        """The library's bindings artifact, which its first load writes: the project that
        holds it holds the DMW library, whoever loaded it there."""
        ...

    def load(self, api: InProcessApi, project_id: ProjectId) -> None:
        """Load the library into the project through `api`, adding only what is missing;
        synchronous. A refusal raises `DmwError` with its reason; what was loaded before stays."""
        ...


@final
class RequiredDmwLibrary:
    """`RequiredLibraries` over module A: the DMW project, once the installation has one."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def required_libraries(self) -> frozenset[ProjectId]:
        project = await self._accounts.installation.dmw_project()
        return frozenset() if project is None else frozenset({project})


@final
class PublishedDmwLibrary:
    """The DMW library new projects pin: set when this start's load has finished, so no
    project pins a version still loading; a project made meanwhile starts in the
    reconciliation that follows, or at a later start's (ADR-0037 D2). Unset while the server
    ships no library. This start moves from loading to installed or failed; publication
    is terminal, even if the reconciliation that follows fails."""

    __slots__ = ("project", "reason", "state")

    def __init__(self) -> None:
        self.state: DmwLibraryState = "loading"
        self.project: ProjectId | None = None
        self.reason: str | None = None


@asynccontextmanager
async def installing_dmw_library(
    application: ASGIApp, resources: ApplicationResources, seed: DmwLibrarySeed | None
) -> AsyncIterator[dict[str, ApplicationResources]]:
    """While the application runs: the lifespan's state, and the DMW library's installation
    if it ships one. On exit, a load still running stops at its next request and is
    awaited."""
    state = {APPLICATION_RESOURCES_STATE_KEY: resources}
    published = resources.dmw_library
    if seed is None or published is None:
        yield state
        return
    stop = threading.Event()
    task = asyncio.create_task(
        install_dmw_library(
            application,
            state,
            accounts=resources.accounts,
            content=resources.content,
            seed=seed,
            stop=stop,
            published=published,
        )
    )
    try:
        yield state
    finally:
        stop.set()
        await task


async def install_dmw_library(  # noqa: PLR0913 - the application and the modules it composes
    application: ASGIApp,
    state: Mapping[str, object],
    *,
    accounts: AccountsModule,
    content: ContentModule,
    seed: DmwLibrarySeed,
    stop: threading.Event,
    published: PublishedDmwLibrary,
) -> None:
    """Ensure the DMW library at the version this release ships, publish it for new
    projects, then the pin in every project. A failure is logged and left for the next
    start; the server keeps serving. `stop` ends the load at its next request, when the
    server shuts down."""
    try:
        await accounts.ensure_storage_ready()
        holder = await content.project_content.find_project_of_item(seed.declaring_item)
        project = await accounts.installation.own_dmw_project(holder)
        started = await accounts.installation.open_session()
        try:
            api = InProcessApi(
                application, state, asyncio.get_running_loop(), started.token.value, stop
            )
            await asyncio.to_thread(seed.load, api, project)
        finally:
            await accounts.installation.close_session(started.session)
        if not stop.is_set():
            # It starts once, at the end of its first load: the history that load replayed
            # earns no label, so every new server reads 1.0.0 (ADR-0033 D2, MA-C7).
            await content.project_starts.start_with_own_content(project)
            published.project = project
            published.state = "installed"
            await upgrade_every_project(accounts, content, project)
            await keep_every_project_pinning(accounts, content, project)
            # Temporary: connections on earlier versions of its import Workflows (its module).
            await repin_import_connections(content, project)
    except Exception as error:
        if published.state == "loading":
            published.reason = (
                error.message
                if isinstance(error, DmwError)
                else "The DMW library could not be installed. See the server log for details."
            )
            published.state = "failed"
        _logger.exception("The DMW library could not be installed; the next start tries again")


async def upgrade_every_project(
    accounts: AccountsModule, content: ContentModule, library: ProjectId
) -> None:
    """Move every project to the DMW process ontology this release ships, the DMW library
    first, as the installation (V21), before any is offered the library's newest version."""
    installation = await accounts.installation.principal()
    projects = [project.id for project in await accounts.projects.list_visible(installation)]
    await content.process_ontology.upgrade_installation(
        [library, *(project for project in projects if project != library)],
        actor=installation.user_id,
        admission=partial(installation_admission, accounts),
        standing=partial(installation_standing, accounts, library),
    )


async def basis_standing(
    _project_id: ProjectId, touched: Sequence[ItemLocation]
) -> SystemMergeStanding:
    """The installation's standing to merge a library pin move that changes only the DMW basis,
    the library's ontology, in any project, whatever its rules say of system changes: Johannes,
    3 Nov, "ontology-only library pin moves are applied automatically, and announced in the
    project". The review's merge rules apply to it as to anyone."""
    return SystemMergeStanding(covered_items=frozenset(touched), second_reviewer_required=no_author)


async def installation_standing(
    accounts: AccountsModule,
    library: ProjectId,
    project_id: ProjectId,
    touched: Sequence[ItemLocation],
) -> SystemMergeStanding | None:
    """The installation's standing to merge its own system change in a project, the move to
    the process ontology (V21) and the DMW library's updates (D3 as amended on 2 Nov): it
    covers the items the change touches, and as their only author needs no second curator.
    The review's merge rules apply to it as to anyone. `None` where the project's rule
    `installation_merges_system_changes` is off (MA-C1, Johannes 2026-10-28: "accepted as
    default and configurable in permissions"): the change waits for its curators. The DMW
    library's own project, which only releases change, always merges. Who may merge in a
    team's project is decided here, built provisionally, awaiting acceptance (AGENTS.md
    `provisional-builds`)."""
    if (
        project_id != library
        and not (
            await accounts.project_settings.in_force(project_id)
        ).installation_merges_system_changes
    ):
        return None
    return SystemMergeStanding(covered_items=frozenset(touched), second_reviewer_required=no_author)


async def installation_admission(accounts: AccountsModule, project_id: ProjectId) -> PinAdmission:
    """The installation admits the DMW library's pin into a project (ADR-0037 D2), with
    module A's one admission (JD-2)."""
    principal = await accounts.installation.principal()

    async def admit(libraries: frozenset[ProjectId]) -> None:
        await accounts.project_settings.require_pinnable(principal, project_id, libraries)

    return admit


async def start_new_project(
    resources: ApplicationResources, project_id: ProjectId, creator: UserId
) -> None:
    """A project just created, whose creator asked for it, starts pinning the DMW library,
    with its starters, on their behalf. While this start's load runs there is none to pin:
    the reconciliation after the load starts it. A failure leaves the project without
    content, logged."""
    accounts, content = resources.accounts, resources.content
    library = None if resources.dmw_library is None else resources.dmw_library.project
    if library is None or library == project_id:
        return
    try:
        await content.project_starts.start(
            project_id,
            library,
            actor=creator,
            admit_pins=await installation_admission(accounts, project_id),
        )
    except DmwError as error:
        _logger.warning(
            "The DMW library was not pinned into the new project",
            extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
        )


async def start_with_own_content(
    resources: ApplicationResources, principal: Principal, project_id: ProjectId
) -> CollectionVersionRef:
    """A project made for its creator's own content (not `starts_with_dmw_library`), such
    as a seed's, starts when its project administrators say that content is loaded: at its
    latest version, once; from then on it is offered the DMW library's versions (D3). A
    project the server started with the library answers its start, as a seed loaded into it
    asks; `ILLEGAL_STATE_TRANSITION` while the server has not started it."""
    accounts = resources.accounts
    overview = await accounts.projects.get(principal, project_id)
    await accounts.access.require(
        principal, Action.MANAGE_PROJECT_SETTINGS, ProjectResource(project_id)
    )
    starts = resources.content.project_starts
    if not overview.project.starts_with_dmw_library:
        return await starts.start_with_own_content(project_id)
    started = await starts.started_at(project_id)
    if started is None:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "This project starts with the DMW library; the server starts it.",
            details={"project_id": str(project_id)},
        )
    return started


@dataclass(frozen=True, slots=True)
class ProjectBasis:
    """What a project inherits as its DMW basis (F63): the DMW library version it pins."""

    pinned: CollectionVersionRef
    release: str | None
    """The DMW process ontology release that version holds as its core; `None` for a
    version older than the core module (F73)."""
    update: ChangeSetId | None
    """The update to the DMW library this release ships, if it waits for the project's
    curators (D3 as amended on 2 Nov, MA-C1)."""


async def project_basis(
    resources: ApplicationResources, library: ProjectId | None, project_id: ProjectId
) -> ProjectBasis | None:
    """The version of `library`, the installation's DMW project, that the project pins,
    directly or through a library; also while a start reloads the library. `None` for the
    DMW project itself, before the installation has one, or for a project that pins none. A
    basis that can't be read is logged and shown as none: it never hides the project."""
    if library is None or library == project_id:
        return None
    content = resources.content
    try:
        pins = await content.project_libraries.latest_library_versions(project_id)
        pinned = next((pin.version for pin in pins if pin.project_id == library), None)
        if pinned is None:
            return None
        core = await content.model_closures.core(pinned)
        latest = await content.project_content.latest_version(library)
        update = (
            None
            if latest == pinned
            else await content.library_updates.waiting_update(project_id, library)
        )
    except DmwError as error:
        _logger.warning(
            "A project's DMW basis could not be read",
            extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
        )
        return None
    return ProjectBasis(
        pinned=pinned,
        release=core.vocabulary.version if core.origin is CoreOrigin.PINNED else None,
        update=update,
    )


async def keep_every_project_pinning(
    accounts: AccountsModule, content: ContentModule, library: ProjectId
) -> None:
    """Every project pins the DMW library (D2). An empty one whose creator asked for it
    (`starts_with_dmw_library`) starts from it now, on the creator's behalf. One with items
    that has started, whether it pins no version or an older one, has the latest applied by
    the installation as a system change, its own items kept, and the offers earlier releases
    left withdrawn (`LibraryUpdates`; D2 and D3 as amended on 2 Nov). Where the project's
    rules keep system changes for its curators (MA-C1), the update waits for them as its one
    offer, unless it moves only the DMW basis (`basis_standing`). A project made for its
    creator's own content, such as a seed's, whose own bindings pin the library, stays as they
    made it until they start it
    (`start_with_own_content`). A project that fails is logged and tried again at the next
    start."""
    installation = await accounts.installation.principal()
    standing = partial(installation_standing, accounts, library)
    for project in await accounts.projects.list_visible(installation):
        if project.id == library:
            continue
        try:
            admission = await installation_admission(accounts, project.id)
            if project.starts_with_dmw_library:
                started = await content.project_starts.start(
                    project.id, library, actor=project.created_by, admit_pins=admission
                )
                if started is not None:
                    continue
            elif await content.project_starts.started_at(project.id) is None:
                continue  # its creator is still loading its content, such as a seed's
            # A start finds items its creator added meanwhile: then it is updated, as any.
            if await content.project_starts.holds_items(project.id):
                updated = await content.library_updates.keep_current(
                    project.id,
                    library,
                    actor=installation.user_id,
                    admission=admission,
                    standing=standing,
                    basis_standing=basis_standing,
                )
                _logger.info(
                    "The DMW library's pin in a project",
                    extra=log_fields(project=str(project.id), update=updated.value),
                )
        except DmwError as error:
            _logger.warning(
                "The DMW library's pin was not kept in a project",
                extra=log_fields(
                    error_code=error.code.identifier,
                    project=str(project.id),
                    error_message=error.message,
                    error_details=dict(error.details),
                ),
            )
