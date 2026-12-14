"""Module A behind module C's ports (threads `ports.py`). The composition root is the one
place that knows both modules, so C never imports A (architecture §4.3)."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.accounts import (
    Action,
    FileToWrite,
    PersonalMemoryPolicy,
    ProjectResource,
    PullRequestDraft,
    SecretToken,
    TokenScope,
    TokenScopeFilter,
    ToolApprovalMode,
)
from dmw.api.routes.content.dependencies import ContentCaller
from dmw.api.routes.data.dependencies import principal_curates
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, TurnId
from dmw.threads import (
    AuthenticatedConnectorIdentity,
    AutoSettlePolicy,
    CuratorStanding,
    IssuedSessionToken,
    MemoryRights,
    OpenedDraftPullRequest,
    PersonalMemoryPolicyName,
    PreferredReasoningLevels,
    ToolApprovalName,
    ToolUploadGrant,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence
    from datetime import timedelta

    from dmw.accounts import AccountsModule, GitHubRepositoryWriter, ScopedTokenGrant
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import ReviewDecisionKind
    from dmw.data import (
        DatasetId,
        DatasetMetadata,
        DatasetVersion,
        ExtractionRecord,
        KnowledgeData,
        Publication,
        VersionRequest,
    )
    from dmw.kernel.ids import AgentSessionKey, ChangeSetId, ItemId, ProjectId, ThreadId, UserId
    from dmw.threads import DraftPullRequest

THREAD_AGENT_SESSION_SCOPE: Final = "thread_agent_session"
SKILLS_ATTRIBUTE: Final = "skills"
SKILLS_AS_FILES: Final = "files"
"""A session token's mark that its skills are files in the Run's box (threads.md T-3c)."""


def skills_are_files(grant: ScopedTokenGrant) -> bool:
    """The session's skills are files in the Run's box: its MCP skill reads are refused, and
    the skills route answers it."""
    return grant.scope.attributes.get(SKILLS_ATTRIBUTE) == SKILLS_AS_FILES


"""The scope kind of MCP tokens (mcp-endpoint.md, Tokens); module A stores it unread."""
TOOL_OUTPUT_UPLOAD_SCOPE: Final = "tool_output_upload"
"""The scope kind of a tool turn's upload token (processes.md P-7)."""


@final
class AccountsMemoryPermissions:
    """Module A's answers for one person's memories, asked afresh for each memory operation
    and cleanup tool (ADR-0031 D5). A disabled or unknown user may do nothing, and their
    agents may not save memories."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def rights(self, project_id: ProjectId, user: UserId) -> MemoryRights:
        principal = await self._accounts.users.active_principal(user)
        actions = (
            await self._accounts.access.permitted_actions(principal, ProjectResource(project_id))
            if principal is not None
            else frozenset()
        )
        return MemoryRights(
            read=Action.READ_PROJECT in actions, administer=Action.MANAGE_MEMBERS in actions
        )

    async def personal_policy(self, user: UserId) -> PersonalMemoryPolicyName:
        principal = await self._accounts.users.active_principal(user)
        if principal is None:
            return "off"
        match (await self._accounts.preferences.read(principal)).personal_memory_policy:
            case PersonalMemoryPolicy.KEEP:
                return "keep"
            case PersonalMemoryPolicy.CONFIRM:
                return "confirm"
            case PersonalMemoryPolicy.OFF:
                return "off"


@final
class AccountsReasoningLevels:
    """A person's preferred reasoning levels and the installation's, asked afresh for each
    turn and listing (Johannes, 3 Nov 16:51). A disabled or unknown user has none of their
    own; the installation's still apply."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def preferred_levels(self, user: UserId) -> PreferredReasoningLevels:
        preferences = self._accounts.preferences
        principal = await self._accounts.users.active_principal(user)
        personal = () if principal is None else (await preferences.read(principal)).reasoning_levels
        installation = await preferences.installation_reasoning_levels()
        return PreferredReasoningLevels(
            personal=MappingProxyType({level.agent_id: level.effort_id for level in personal}),
            installation=MappingProxyType(
                {level.agent_id: level.effort_id for level in installation}
            ),
        )


@final
class GitHubDraftPullRequests:
    """Module A's GitHub App writes what a person confirmed in a built-in step, as the
    installation (ADR-0037 D8; built provisionally, awaiting acceptance): an ontology release
    or a change proposed upstream. Who may do it was decided before, by `make_release`."""

    __slots__ = ("_writer",)

    def __init__(self, writer: GitHubRepositoryWriter) -> None:
        self._writer = writer

    async def open_draft_pull_request(self, draft: DraftPullRequest) -> OpenedDraftPullRequest:
        opened = await self._writer.open_draft_pull_request(
            PullRequestDraft(
                repository=draft.repository,
                base_branch=draft.base_branch,
                branch=draft.branch,
                files=tuple(FileToWrite(file.path, file.content) for file in draft.files),
                commit_message=draft.commit_message,
                title=draft.title,
                body=draft.body,
                base_commit=draft.base_commit,
            )
        )
        return OpenedDraftPullRequest(
            number=opened.number,
            url=opened.url,
            branch=opened.branch,
            commit=opened.commit,
            already_open=opened.already_open,
            base_rewritten=opened.base_rewritten,
        )


@final
class KnowledgeDataReleases:
    """Module D's releases and ResearchSpace publishing, for the release Workflow's built-in
    steps: the same services the release routes call."""

    __slots__ = ("_knowledge",)

    def __init__(self, knowledge: KnowledgeData) -> None:
        self._knowledge = knowledge

    async def release_dataset(
        self, project_id: ProjectId, *, metadata: DatasetMetadata, request: VersionRequest
    ) -> DatasetVersion:
        return await self._knowledge.releases.release_dataset(
            project_id, metadata=metadata, request=request
        )

    async def version(self, dataset_id: DatasetId, number: int) -> DatasetVersion:
        return await self._knowledge.datasets.version(dataset_id, number)

    async def require_publishing(self, project_id: ProjectId) -> None:
        await self._knowledge.researchspace.require_publishing(project_id)

    async def export_release(self, version: DatasetVersion, actor: UserId) -> Publication:
        return await self._knowledge.researchspace.export_release(version, actor)


@final
class AccountsChangeSetCuration:
    """The review routes' own answers (`ContentCaller`), for the acting curator while they
    are still active: a Thread's review step decides with the same coverage as a route."""

    __slots__ = ("_accounts", "_content")

    def __init__(self, accounts: AccountsModule, content: ContentModule) -> None:
        self._accounts = accounts
        self._content = content

    async def standing(
        self,
        project_id: ProjectId,
        actor: UserId,
        touched: Sequence[ItemLocation],
        decision: ReviewDecisionKind,
        *,
        change_set_id: ChangeSetId | None,
    ) -> CuratorStanding:
        principal = await self._accounts.users.active_principal(actor)
        if principal is None:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "The acting account is not active.")
        caller = ContentCaller(principal=principal, accounts=self._accounts, content=self._content)
        covered = await caller.covered_for_decision(project_id, touched, decision, change_set_id)
        return CuratorStanding(
            covered_items=covered,
            grants=await caller.curation_grants_for(project_id, tuple(covered)),
            second_reviewer_required=await caller.second_reviewer_required(project_id),
        )

    async def merges_corpus_change(self, actor: UserId, change_set_id: ChangeSetId) -> bool:
        principal = await self._accounts.users.active_principal(actor)
        if principal is None:
            return False
        caller = ContentCaller(principal=principal, accounts=self._accounts, content=self._content)
        return await caller.merges_corpus_change(change_set_id)


@final
class AccountsResultCuration:
    """Who decides a result in its acceptance step: the data routes' own rule, for the
    acting curator while they are still active (ADR-0026 slice 3a)."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def curates(self, actor: UserId, record: ExtractionRecord) -> bool:
        principal = await self._accounts.users.active_principal(actor)
        return principal is not None and await principal_curates(self._accounts, principal, record)


@final
class AccountsAutoSettlePolicies:
    """Who chose auto-settle (their own preference, F69), and the projects each one lists."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def auto_settling(self) -> list[AutoSettlePolicy]:
        policies: list[AutoSettlePolicy] = []
        for user_id, after in await self._accounts.preferences.auto_settling():
            principal = await self._accounts.users.active_principal(user_id)
            inactive_for = after.inactive_for
            if principal is None or inactive_for is None:
                continue
            projects = await self._accounts.projects.list_readable(principal)
            policies.append(
                AutoSettlePolicy(
                    user_id=user_id,
                    inactive_for=inactive_for,
                    project_ids=tuple(project.id for project in projects),
                )
            )
        return policies


@final
class AccountsRemovedProjects:
    """Module A's deleted projects, for the work module C does unasked (F121)."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def is_removed(self, project_id: ProjectId) -> bool:
        return await self._accounts.projects.is_removed(project_id)


@final
class AccountsProjectReaders:
    """`read_project` for a connector turn's host while they are still active."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def may_read(self, project_id: ProjectId, user: UserId) -> bool:
        principal = await self._accounts.users.active_principal(user)
        return principal is not None and await self._accounts.access.can(
            principal, Action.READ_PROJECT, ProjectResource(project_id)
        )


async def people_curating(
    accounts: AccountsModule,
    content: ContentModule,
    project_id: ProjectId,
    people: Collection[UserId],
    items: Sequence[ItemLocation],
) -> frozenset[UserId]:
    """The active ones among `people` who curate one of `items`, by the review routes' own
    answer (`ContentCaller`); for `AccountsPeoplePermissions.curating`."""
    found: set[UserId] = set()
    for user_id in people:
        principal = await accounts.users.active_principal(user_id)
        if principal is None:
            continue
        caller = ContentCaller(principal=principal, accounts=accounts, content=content)
        if await caller.coverage_of(project_id, items):
            found.add(user_id)
    return frozenset(found)


@final
class AccountsLibraryPinPermission:
    """Module A's `require_pinnable` (JD-2) for an acting user who is still active."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def require_pinnable(
        self, project_id: ProjectId, actor: UserId, libraries: Collection[ProjectId]
    ) -> None:
        principal = await self._accounts.users.active_principal(actor)
        if principal is None:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "The acting account is not active.")
        await self._accounts.project_settings.require_pinnable(principal, project_id, libraries)


@final
class AccountsConnectorIdentity:
    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    def issue_challenge(self) -> tuple[str, str]:
        challenge = self._accounts.connector_authentication.issue_challenge()
        return challenge.nonce, challenge.server_origin

    async def authenticate(
        self, *, nonce: str, connector_id: ConnectorId, signature: str
    ) -> AuthenticatedConnectorIdentity:
        await self._accounts.ensure_storage_ready()
        authenticated = await self._accounts.connector_authentication.authenticate(
            nonce=nonce, connector_id=connector_id, signature=signature
        )
        return AuthenticatedConnectorIdentity(
            connector_id=authenticated.connector.id, user_id=authenticated.principal.user_id
        )

    async def is_active(self, connector_id: ConnectorId) -> bool:
        return (
            await self._accounts.connector_authentication.active_connector(connector_id) is not None
        )

    async def tool_approval(self, connector_id: ConnectorId) -> ToolApprovalName:
        connector = await self._accounts.connector_authentication.active_connector(connector_id)
        if connector is None or connector.tool_approval is not ToolApprovalMode.AUTOMATIC:
            return "ask_in_app"
        return "automatic"

    async def switched_off_tools(self, connector_id: ConnectorId) -> frozenset[ItemId]:
        connector = await self._accounts.connector_authentication.active_connector(connector_id)
        if connector is None:
            return frozenset()
        return frozenset(tool.item_id for tool in connector.switched_off_tools)


@final
class AccountsSessionTokens:
    __slots__ = ("_accounts", "_lifetime")

    def __init__(self, accounts: AccountsModule, *, lifetime: timedelta) -> None:
        self._accounts = accounts
        self._lifetime = lifetime

    async def issue(  # noqa: PLR0913 - keyword-only facts of one session
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        session_key: AgentSessionKey,
        connector_id: ConnectorId,
        skills_as_files: bool,
    ) -> IssuedSessionToken:
        issued = await self._accounts.scoped_tokens.issue(
            user_id=host,
            project_id=project_id,
            scope=TokenScope(
                kind=THREAD_AGENT_SESSION_SCOPE,
                attributes={
                    "thread_id": str(thread_id),
                    "session_key": str(session_key),
                    "connector_id": str(connector_id),
                    **({SKILLS_ATTRIBUTE: SKILLS_AS_FILES} if skills_as_files else {}),
                },
            ),
            lifetime=self._lifetime,
        )
        return IssuedSessionToken(token=issued.token.value, expires_at=issued.record.expires_at)

    async def revoke_session(self, session_key: AgentSessionKey) -> None:
        await self._revoke({"session_key": str(session_key)})

    async def revoke_thread(self, thread_id: ThreadId) -> None:
        await self._revoke({"thread_id": str(thread_id)})

    async def revoke_connector(self, connector_id: ConnectorId) -> None:
        await self._revoke({"connector_id": str(connector_id)})

    async def authenticate(self, token: str) -> ScopedTokenGrant:
        """For the MCP endpoint: the grant of a presented token, if it is one of these."""
        return await self._accounts.scoped_tokens.authenticate(SecretToken(token))

    async def _revoke(self, attributes: dict[str, str]) -> None:
        await self._accounts.scoped_tokens.revoke(
            TokenScopeFilter(kind=THREAD_AGENT_SESSION_SCOPE, attributes=attributes)
        )


@final
class AccountsToolUploadTokens:
    """One upload token per tool turn that has large outputs, for the connector's PUTs."""

    __slots__ = ("_accounts", "_lifetime")

    def __init__(self, accounts: AccountsModule, *, lifetime: timedelta) -> None:
        self._accounts = accounts
        self._lifetime = lifetime

    async def issue(
        self,
        *,
        host: UserId,
        project_id: ProjectId,
        thread_id: ThreadId,
        turn_id: TurnId,
        connector_id: ConnectorId,
    ) -> IssuedSessionToken:
        issued = await self._accounts.scoped_tokens.issue(
            user_id=host,
            project_id=project_id,
            scope=TokenScope(
                kind=TOOL_OUTPUT_UPLOAD_SCOPE,
                attributes={
                    "thread_id": str(thread_id),
                    "turn_id": str(turn_id),
                    "connector_id": str(connector_id),
                },
            ),
            lifetime=self._lifetime,
        )
        return IssuedSessionToken(token=issued.token.value, expires_at=issued.record.expires_at)

    async def authenticate(self, token: str) -> ToolUploadGrant | None:
        try:
            await self._accounts.ensure_storage_ready()
            grant = await self._accounts.scoped_tokens.authenticate(SecretToken(token))
            if grant.scope.kind != TOOL_OUTPUT_UPLOAD_SCOPE:
                return None
            return ToolUploadGrant(
                turn_id=TurnId.parse(grant.scope.attributes["turn_id"]),
                connector_id=ConnectorId.parse(grant.scope.attributes["connector_id"]),
            )
        except (DmwError, KeyError):
            return None

    async def revoke_turn(self, turn_id: TurnId) -> None:
        await self._accounts.scoped_tokens.revoke(
            TokenScopeFilter(kind=TOOL_OUTPUT_UPLOAD_SCOPE, attributes={"turn_id": str(turn_id)})
        )


@final
class AccountsParticipantDirectory:
    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def display_names(self, user_ids: Collection[UserId]) -> Mapping[str, str]:
        names = await self._accounts.users.display_names(user_ids)
        return {str(user_id): name for user_id, name in names.items()}

    async def project_name(self, project_id: ProjectId) -> str | None:
        return (await self._accounts.projects.names([project_id])).get(project_id)
