"""The installation's own account and its project "DMW" (ADR-0037 D1, D5).

The installation is an account of kind `installation`, named "DMW". It owns the DMW
project, which holds the DMW library every project pins, and loads that library at every
start. It has no password: it signs in only in the server's process (`open_session`).

The DMW project is the project marked as the installation's. An installation from before
ADR-0037 has the library in a project a person loaded; the installation adopts that one,
keeping its commits, change sets and members, instead of making another.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.accounts.domain.permissions import Principal
from dmw.accounts.domain.sessions import (
    Authentication,
    AuthenticationMethod,
    SessionTransport,
)
from dmw.accounts.domain.users import AccountKind, AccountRole, AccountState, User
from dmw.accounts.domain.values import DisplayName, EmailAddress, ProjectName
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ProjectAccessChanged
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.sessions import Session
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.permission_groups.starter import StarterGroups
    from dmw.accounts.services.projects import ProjectService
    from dmw.accounts.services.sessions import SessionService, StartedSession
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId

INSTALLATION_NAME: Final = "DMW"
"""The installation's account name, and its project's."""
INSTALLATION_EMAIL: Final = "installation@dmw.invalid"
"""A unique address that reaches nobody: the account gets no mail and no password."""


@final
class InstallationService:
    __slots__ = ("_clock", "_events", "_projects", "_sessions", "_starter", "_storage")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        sessions: SessionService,
        projects: ProjectService,
        starter: StarterGroups,
        clock: Clock,
        events: EventBus,
    ) -> None:
        self._events = events
        self._storage = storage
        self._sessions = sessions
        self._projects = projects
        self._starter = starter
        self._clock = clock

    async def account(self) -> User:
        """The installation's account, made at its first start."""
        found = await self._storage.users.find_installation()
        if found is not None:
            return found
        account = User(
            id=UserId.generate(),
            email=EmailAddress(INSTALLATION_EMAIL),
            display_name=DisplayName(INSTALLATION_NAME),
            account_role=AccountRole.ADMINISTRATOR,
            state=AccountState.ACTIVE,
            created_at=self._clock.now(),
            email_verified=True,
            kind=AccountKind.INSTALLATION,
        )
        outcome = await self._storage.users.insert(account, None, first_administrator=False)
        if outcome is not AccountInsert.INSERTED:
            # Another start made it meanwhile; or a person holds the address, which no one can.
            found = await self._storage.users.find_installation()
            if found is None:
                raise DmwError(
                    ErrorCode.INTERNAL_ERROR,
                    f"An account other than the installation's holds {INSTALLATION_EMAIL}.",
                )
            return found
        return account

    async def principal(self) -> Principal:
        account = await self.account()
        return Principal(user_id=account.id, account_role=account.account_role)

    async def open_session(self) -> StartedSession:
        """A bearer session for the installation, for the server's own requests to its API
        in process. End it with `close_session` when they are done."""
        account = await self.account()
        authentication = Authentication(
            user_id=account.id,
            method=AuthenticationMethod.INSTALLATION,
            credential_generation=account.credential_generation,
        )
        return await self._sessions.start(authentication, SessionTransport.BEARER)

    async def close_session(self, session: Session) -> None:
        await self._sessions.log_out(session.id)

    async def loads_own_library(self, session: Session, project_id: ProjectId) -> bool:
        """Whether a request of `session` in the project is the installation's own load of the
        library it ships: a session `open_session` started, in the DMW project. An account's
        role or permissions never make it one."""
        account = await self._storage.users.find_installation()
        return (
            session.authentication_method is AuthenticationMethod.INSTALLATION
            and account is not None
            and session.user_id == account.id
            and project_id == await self.dmw_project()
        )

    async def dmw_project(self) -> ProjectId | None:
        """The DMW project, once the installation has one."""
        project = await self._storage.projects.find_installation_owned()
        return None if project is None else project.id

    async def own_dmw_project(self, holding_the_library: ProjectId | None) -> ProjectId:
        """The DMW project: the one marked; else `holding_the_library`, the project an older
        installation loaded the DMW library into, adopted and renamed "DMW"; else a new
        project "DMW". The installation administers it in every case."""
        existing = await self.dmw_project()
        if existing is not None:
            return existing
        account = await self.account()
        name = ProjectName(INSTALLATION_NAME)
        project_id = holding_the_library
        adopted = project_id is not None and await self._storage.projects.adopt(project_id, name)
        if adopted and project_id is not None:
            # Only DMW's updates change it from now on: everyone's work there ends (SOT-01c).
            await self._events.publish(
                ProjectAccessChanged(
                    user_ids=None, project_ids=frozenset({project_id}), at=self._clock.now()
                )
            )
        if project_id is None or not adopted:
            created = await self._projects.create(
                await self.principal(), name, installation_owned=True
            )
            project_id = created.id
        await self._administer(project_id, account)
        return project_id

    async def _administer(self, project_id: ProjectId, account: User) -> None:
        """Put the installation into its project's Administrators, as it would be had it
        created the project."""
        await self._starter.join(
            project_id, SystemGroup.PROJECT_ADMINISTRATORS, account.id, actor=account.id
        )
