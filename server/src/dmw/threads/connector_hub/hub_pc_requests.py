"""What the server asks of one connected PC (connector-protocol.md): pushes it sends, and
requests it waits for an answer to (`pc_requests`). Part of the connector hub, which keeps
the connections; split out so the hub keeps to serving and its registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.connector_hub import outbound
from dmw.threads.connector_hub.pc_requests import (
    ask_agent_sign_in,
    ask_agent_sign_out,
    ask_draft_read,
    ask_page_open,
    ask_tested_program,
    send_update_install,
)
from dmw.threads.protocol.workspace_messages import WORKSPACES_FEATURE

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId
    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.connector_hub.hub import HubPolicy
    from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered, UpdateRequestOutcome
    from dmw.threads.protocol.agent_program_messages import AgentProgramChoice
    from dmw.threads.protocol.agent_sign_in_messages import AgentSignInStart
    from dmw.threads.protocol.agent_sign_out_messages import AgentSignOutRequest, AgentSignOutStart
    from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable
    from dmw.threads.protocol.page_messages import PageOpening, PageSection
    from dmw.threads.protocol.workspace_messages import WorkspaceChanged, WorkspaceSourceMoved

_FRAME_ENVELOPE_BYTES: Final = 65536
"""Room in an answer frame for everything but a draft's text."""


class PcRequests(ABC):
    __slots__ = ()
    _now: Callable[[], datetime]
    _policy: HubPolicy

    @abstractmethod
    def connection(self, connector_id: ConnectorId) -> ConnectorConnection | None: ...

    async def push_workspace_changed(
        self, connection: ConnectorConnection, payload: WorkspaceChanged
    ) -> bool:
        """Tell a connector about a workspace; False if it did not agree to `workspaces/1`
        or its socket is gone."""
        if WORKSPACES_FEATURE not in connection.features:
            return False
        return await connection.send(outbound.workspace_changed(self._now(), payload))

    async def push_workspace_source_moved(
        self, connection: ConnectorConnection, payload: WorkspaceSourceMoved
    ) -> bool:
        if WORKSPACES_FEATURE not in connection.features:
            return False
        return await connection.send(outbound.workspace_source_moved(self._now(), payload))

    async def push_capabilities_refresh(
        self, connector_id: ConnectorId, agent_id: str | None
    ) -> bool:
        """Ask a connected connector to read its agents' models and catalogues and the API
        listings again (capabilities.md, D17); it sends a new report when done. False when
        it is not connected."""
        connection = self.connection(connector_id)
        if connection is None:
            return False
        return await connection.send(outbound.capabilities_refresh(self._now(), agent_id))

    async def open_page(
        self, connector_id: ConnectorId, section: PageSection
    ) -> PageOpening | PcRequestUnanswered:
        """Ask a connected connector to open its own page on its PC at `section`, signed in
        with a link only it makes (F85), and wait for its answer. Raises `connector_offline`
        when it is not connected."""
        return await ask_page_open(self._connected(connector_id), self._now(), section)

    async def read_draft(
        self, connector_id: ConnectorId, turn_id: str
    ) -> DraftText | DraftUnavailable | PcRequestUnanswered:
        """The draft file of a turn running on a connected connector (T-3b). Its text must fit
        an answer frame, even with every character escaped, so it gets under half the frame
        limit. Raises `connector_offline` when the connector is not connected."""
        maximum_bytes = (self._policy.maximum_frame_bytes - _FRAME_ENVELOPE_BYTES) // 2
        return await ask_draft_read(
            self._connected(connector_id), self._now(), turn_id, maximum_bytes
        )

    async def ask_to_install_update(self, connector_id: ConnectorId) -> UpdateRequestOutcome:
        """Pass the owner's Update to the PC's tray (F159; `send_update_install`)."""
        return await send_update_install(self._connected(connector_id), self._now())

    async def start_agent_sign_in(
        self, connector_id: ConnectorId, agent_id: str
    ) -> AgentSignInStart | PcRequestUnanswered:
        """Ask a connected connector to start one agent's own login on its PC (F122), and
        wait for its answer. Only the person there completes it. Raises `connector_offline`
        when it is not connected."""
        return await ask_agent_sign_in(self._connected(connector_id), self._now(), agent_id)

    async def start_agent_sign_out(
        self, connector_id: ConnectorId, request: AgentSignOutRequest
    ) -> AgentSignOutStart | PcRequestUnanswered:
        """Ask a connected connector to sign one agent out on its PC, or to change its account,
        and wait for its answer. Raises `connector_offline` when it is not connected."""
        return await ask_agent_sign_out(self._connected(connector_id), self._now(), request)

    async def use_tested_program(
        self, connector_id: ConnectorId, agent_id: str
    ) -> AgentProgramChoice | PcRequestUnanswered:
        """Ask a connected connector that one agent run the program its release pins (ADR-0046
        D-5), and wait for its answer. The request names only the agent. Raises
        `connector_offline` when it is not connected."""
        return await ask_tested_program(self._connected(connector_id), self._now(), agent_id)

    def _connected(self, connector_id: ConnectorId) -> ConnectorConnection:
        connection = self.connection(connector_id)
        if connection is None:
            raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The connector is not connected now.")
        return connection
