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

from dmw.accounts.domain.permissions import Principal
from dmw.accounts.domain.projects import Membership, ProjectRole
from dmw.accounts.domain.sessions import (
    Authentication,
    AuthenticationMethod,
    SessionTransport,
)
from dmw.accounts.domain.users import AccountKind, AccountRole, AccountState, User
from dmw.accounts.domain.values import DisplayName, EmailAddress, ProjectName
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.sessions import Session
    from dmw.accounts.persistence.storage import AccountsStorage
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.projects import ProjectService
    from dmw.accounts.services.sessions import SessionService, StartedSession
    from dmw.kernel.ids import ProjectId

INSTALLATION_NAME: Final = "DMW"
"""The installation's account name, and its project's."""
INSTALLATION_EMAIL: Final = "installation@dmw.invalid"
"""A unique address that reaches nobody: the account gets no mail and no password."""


@final
class InstallationService:
    __slots__ = ("_clock", "_history", "_projects", "_sessions", "_storage")

    def __init__(
        self,
        *,
        storage: AccountsStorage,
        sessions: SessionService,
        projects: ProjectService,
        history: PermissionHistoryService,
        clock: Clock,
    ) -> None:
        self._storage = storage
        self._sessions = sessions
        self._projects = projects
        self._history = history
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
        if project_id is None or not await self._storage.projects.adopt(project_id, name):
            created = await self._projects.create(await self.principal(), name)
            await self._storage.projects.adopt(created.id, name)
            project_id = created.id
        await self._administer(project_id, account)
        return project_id

    async def _administer(self, project_id: ProjectId, account: User) -> None:
        """Make the installation a project administrator of its project, as it would be had
        it created the project."""
        membership = await self._storage.memberships.find(project_id, account.id)
        if membership is None:
            await self._storage.memberships.insert(
                Membership(
                    project_id=project_id,
                    user_id=account.id,
                    role=ProjectRole.PROJECT_ADMINISTRATOR,
                    added_by=account.id,
                    added_at=self._clock.now(),
                )
            )
            await self._history.membership_granted(
                project_id, account.id, ProjectRole.PROJECT_ADMINISTRATOR, actor=account.id
            )
        elif membership.role is not ProjectRole.PROJECT_ADMINISTRATOR:
            await self._storage.memberships.change_role(
                project_id, account.id, ProjectRole.PROJECT_ADMINISTRATOR
            )
            await self._history.project_role_changed(
                project_id, account.id, ProjectRole.PROJECT_ADMINISTRATOR, actor=account.id
            )
