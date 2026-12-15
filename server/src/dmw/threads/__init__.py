"""Threads (module C). Spec: docs/components/threads.md.

Owns Threads, their ordered entry log, turns, agent sessions, hosts, forks, usage and the
search index. Starts a Thread from a Workflow version, appends messages, decides when the
agent acts, hands each turn to the host's connector exactly once, records results, forks,
hands off and searches. Holds the connector hub (connector-protocol.md) and the browser
live hub (T-15).

May import project content (B), knowledge data (D) and the kernel. Other modules and the
API use only what this package exports, and the batch area's names from
`dmw.threads.public.batches`, as content's public areas (Q-132); module A reaches it through
the ports in `ports.py`, filled in by the composition root.
"""

from dmw.threads.capabilities.matching import RequirementEvaluation
from dmw.threads.capabilities.resolution import (
    CapabilityClaim,
    ResolvedCapability,
    RouteCapabilities,
    agent_unavailability,
    api_route_unavailability,
)
from dmw.threads.connector_hub.connection import ConnectorConnection
from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
from dmw.threads.connector_hub.release_channel import (
    ReleaseChannel,
    is_release_version,
    nothing_newer,
)
from dmw.threads.connector_hub.transport import (
    BinaryFrame,
    CloseCode,
    ConnectorSocket,
    ReceivedFrame,
    SocketClosed,
    TextFrame,
)
from dmw.threads.domain.call_lines import (
    CallLine,
    check_call_line,
    fill_call_line,
    found_call_line,
)
from dmw.threads.domain.capability_basis import (
    CapabilitySource,
    RequirementBasis,
    RequirementOutcome,
    RouteUnavailability,
    TurnCapabilityBasis,
)
from dmw.threads.domain.entries import (
    ChangeSetReviewAnswer,
    CorrectionBase,
    KeptInputChange,
    MergeAcknowledgementAnswer,
    OutcomeNoticePayload,
    ReleaseAnswer,
    ThreadEntry,
)
from dmw.threads.domain.fork_admission import PermissionSource, SourcedRefusal, fork_refusal
from dmw.threads.domain.lifecycles import (
    HostOfferState,
    StepProgressState,
    ThreadState,
    TurnState,
)
from dmw.threads.domain.maintained_rebuilds import MaintainedRebuild, RebuildState
from dmw.threads.domain.message_entries import EntryMention, Mention
from dmw.threads.domain.path_corrections import (
    CORRECT_RESULT_TOOL,
    CORRECTION_MESSAGES,
    CORRECTION_REVIEW_ENTRY,
    asking_messages,
)
from dmw.threads.domain.path_types import TurnExecutor
from dmw.threads.domain.placements import (
    PERSON_PLACEMENT_EVENTS,
    PlacementEvent,
    PlacementState,
    ThreadPlacement,
)
from dmw.threads.domain.projected_values import ProjectedValue
from dmw.threads.domain.recordings import ImportedExample, RecordedThread
from dmw.threads.domain.settings import StartRoutes, ThreadBindings, ThreadSettings
from dmw.threads.domain.status_projection import ThreadFacts
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    ChangeSetResult,
    InstanceDataSet,
    InstanceEvidence,
    InstanceStatement,
    PlaceholderUse,
    RecordedProblem,
    StructuredOutput,
    ToolCallLine,
    ToolValueOutput,
    TurnSkill,
)
from dmw.threads.domain.turn_record import TurnRecord
from dmw.threads.domain.viewer_actions import (
    HostLacking,
    ThreadViewer,
    ViewerPermissions,
    thread_viewer,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.frozen_scopes.versions import FrozenSourceVersion
from dmw.threads.import_retirements.service import RetirementReport
from dmw.threads.knowledge_recording.service import KnowledgeDataIntake, KnowledgeHandoff
from dmw.threads.live.hub import BrowserSocket, LiveConnection
from dmw.threads.live.messages import (
    BrowserToServerMessage,
    LiveErrorMessage,
    ServerToBrowserMessage,
    Subscribe,
    SubscribeProject,
    ThreadListing,
    Unsubscribe,
    UnsubscribeProject,
)
from dmw.threads.live.schema_export import write_thread_live_schemas
from dmw.threads.memories import (
    AgentMemoryPolicy,
    CleanupReport,
    Memory,
    MemoryAttachment,
    MemoryDraft,
    MemoryEvent,
    MemoryReading,
    MemoryState,
    OriginKind,
    ResolvedSource,
    SourceDraft,
    ThreadMemories,
    may_change,
    may_confirm,
)
from dmw.threads.module import ThreadsModule, build_threads_module
from dmw.threads.persistence.html_pages import HtmlPageFilter, HtmlPageListing
from dmw.threads.persistence.run_counts import RunCounts, count_project_runs, workflows_run
from dmw.threads.persistence.sessions_offers import StoredHostOffer
from dmw.threads.persistence.thread_records import ThreadRecord
from dmw.threads.ports import (
    AuthenticatedConnectorIdentity,
    AutoSettlePolicy,
    ChangeSetCuration,
    ConnectorIdentity,
    CuratorStanding,
    DraftFile,
    DraftPullRequest,
    DraftPullRequests,
    IssuedSessionToken,
    MemoryPermissions,
    MemoryRights,
    OpenedDraftPullRequest,
    ParticipantDirectory,
    PersonalMemoryPolicyName,
    PreferredReasoningLevels,
    RemovedProjects,
    RunPermission,
    SessionTokens,
    ToolApprovalName,
    ToolUploadGrant,
    ToolUploadTokens,
)
from dmw.threads.preparation.given_tools import RUN_TOOL
from dmw.threads.preparation.prompt_parts import PromptPart, PromptParts
from dmw.threads.preparation.step_catalogue.catalogue import DMW_TOOLS, ThreadsStepCatalogue
from dmw.threads.preparation.talk_turns import correctable_review
from dmw.threads.preparation.turn_skills import rendered_turn_skills
from dmw.threads.protocol.agent_program_messages import AgentProgramChoice
from dmw.threads.protocol.agent_sign_in_messages import AgentSignInStart
from dmw.threads.protocol.agent_sign_out_messages import (
    AgentSignOutAction,
    AgentSignOutRequest,
    AgentSignOutStart,
)
from dmw.threads.protocol.capabilities import CapabilityReport, OfferedPermissionMode
from dmw.threads.protocol.page_messages import PageOpening, PageSection
from dmw.threads.protocol.schema_export import write_connector_protocol_schemas
from dmw.threads.protocol.tool_approval_messages import (
    PendingToolApproval,
    ToolApprovalChoice,
    ToolApprovalOutcome,
)
from dmw.threads.protocol.tool_runs import (
    FILE_SET_PAGE_ENTRIES,
    FileContentsPage,
    FileContentsRead,
    FileSetPage,
)
from dmw.threads.protocol.tool_turns import tool_value_digest
from dmw.threads.protocol.turns import (
    AgentRoute,
    AgentSetupKind,
    ApiKeyRoute,
    PermissionModeKind,
    TurnKind,
    TurnOutcome,
    TurnRoute,
    TurnTools,
)
from dmw.threads.protocol.update_messages import UpdateRequested
from dmw.threads.protocol.values import WEBSOCKET_SUBPROTOCOL, LocalName
from dmw.threads.protocol.workspace_messages import (
    MountPolicy,
    WorkspaceChanged,
    WorkspaceMount,
    WorkspaceSourceMoved,
)
from dmw.threads.run_erasure.inventory import ErasureInventory, ErasureSummary
from dmw.threads.run_erasure.operation import ErasureKeptKind
from dmw.threads.server_keys import (
    ApiKind,
    KeyState,
    KeyUsage,
    LimitSource,
    ProviderSpend,
    ServerHostAccounts,
    ServerHostRecord,
    ServerKey,
    ServerKeys,
    ServerKeyUsers,
    SpendProvider,
    build_server_keys,
)
from dmw.threads.server_keys import Budget as KeyBudget
from dmw.threads.services.mcp_calls.mcp_tool_calls import SessionTools, ToolCallRecord
from dmw.threads.services.mcp_calls.result_parts import HeldResult, ResultParts
from dmw.threads.services.mcp_calls.submissions import ActiveTurn
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from dmw.threads.services.output_checks.instance_data_drafts import (
    InstanceDataDraft,
    read_instance_data_draft,
)
from dmw.threads.services.output_checks.span_anchoring import ThreadsQuoteAnchoring
from dmw.threads.services.thread_actions.agent_talks import TalkRequest, talk_review_after
from dmw.threads.services.thread_actions.change_set_reviews import ReviewAnswer
from dmw.threads.services.thread_actions.fork_planning import ForkPreview, ForkRequest
from dmw.threads.services.thread_actions.imports import (
    RecordingProvenance,
    ThreadImportRequest,
    ThreadImports,
)
from dmw.threads.services.thread_actions.memory_answers import KeepMemoryAnswer, PassageAnswer
from dmw.threads.services.thread_actions.offers import OpenHostOffer
from dmw.threads.services.thread_actions.workflow_switches import (
    OutputChoice,
    SwitchOptions,
    SwitchRefusal,
)
from dmw.threads.services.thread_log.guards import thread_not_found
from dmw.threads.services.thread_reads.automatic_hosting import AutomaticHost
from dmw.threads.services.thread_reads.facts import thread_facts
from dmw.threads.services.thread_reads.read_values import ConnectorStatus, SearchHit
from dmw.threads.services.thread_reads.reads import ThreadOverview, ThreadStepPlan, TurnProvenance
from dmw.threads.services.thread_reads.route_options import RouteOption, RouteOptionListing, TurnFit
from dmw.threads.services.tool_turns.tool_uploads import StoredUpload, ToolUploads
from dmw.threads.services.turns.presence import ConnectorPresence, OnlineConnector
from dmw.threads.services.turns.runner_parts import LoadedThread
from dmw.threads.workflow_saving.planning import WorkflowPick
from dmw.threads.workflow_saving.service import SavedStep, SavedWorkflow, WorkflowSaving

__all__ = [
    "CORRECTION_MESSAGES",
    "CORRECTION_REVIEW_ENTRY",
    "CORRECT_RESULT_TOOL",
    "DMW_TOOLS",
    "FILE_SET_PAGE_ENTRIES",
    "PERSON_PLACEMENT_EVENTS",
    "RUN_TOOL",
    "WEBSOCKET_SUBPROTOCOL",
    "ActiveTurn",
    "AgentMemoryPolicy",
    "AgentProgramChoice",
    "AgentRoute",
    "AgentSetupKind",
    "AgentSignInStart",
    "AgentSignOutAction",
    "AgentSignOutRequest",
    "AgentSignOutStart",
    "AnnotationDraft",
    "AnnotationSet",
    "ApiKeyRoute",
    "ApiKind",
    "AuthenticatedConnectorIdentity",
    "AutoSettlePolicy",
    "AutomaticHost",
    "BinaryFrame",
    "BrowserSocket",
    "BrowserToServerMessage",
    "CallLine",
    "CapabilityClaim",
    "CapabilityReport",
    "CapabilitySource",
    "ChangeSetCuration",
    "ChangeSetResult",
    "ChangeSetReviewAnswer",
    "CleanupReport",
    "CloseCode",
    "ConnectorConnection",
    "ConnectorIdentity",
    "ConnectorPresence",
    "ConnectorSocket",
    "ConnectorStatus",
    "CorrectionBase",
    "CuratorStanding",
    "DraftFile",
    "DraftPullRequest",
    "DraftPullRequests",
    "EntryMention",
    "ErasureInventory",
    "ErasureKeptKind",
    "ErasureSummary",
    "FileContentsPage",
    "FileContentsRead",
    "FileSetPage",
    "ForkPreview",
    "ForkRequest",
    "FrozenSourceVersion",
    "HeldResult",
    "HostLacking",
    "HostOfferState",
    "HtmlPageFilter",
    "HtmlPageListing",
    "ImportedExample",
    "InstanceDataDraft",
    "InstanceDataSet",
    "InstanceEvidence",
    "InstanceStatement",
    "IssuedSessionToken",
    "KeepMemoryAnswer",
    "KeptInputChange",
    "KeyBudget",
    "KeyState",
    "KeyUsage",
    "KnowledgeDataIntake",
    "KnowledgeHandoff",
    "LimitSource",
    "LiveConnection",
    "LiveErrorMessage",
    "LoadedThread",
    "LocalName",
    "MaintainedRebuild",
    "Memory",
    "MemoryAttachment",
    "MemoryDraft",
    "MemoryEvent",
    "MemoryPermissions",
    "MemoryReading",
    "MemoryRights",
    "MemoryState",
    "Mention",
    "MergeAcknowledgementAnswer",
    "MountPolicy",
    "OfferedPermissionMode",
    "OnlineConnector",
    "OpenHostOffer",
    "OpenedDraftPullRequest",
    "OriginKind",
    "OutcomeNoticePayload",
    "OutputChoice",
    "PageOpening",
    "PageSection",
    "ParticipantDirectory",
    "PassageAnswer",
    "PcRequestUnanswered",
    "PendingToolApproval",
    "PermissionModeKind",
    "PermissionSource",
    "PersonalMemoryPolicyName",
    "PlaceholderUse",
    "PlacementEvent",
    "PlacementState",
    "PreferredReasoningLevels",
    "ProjectedValue",
    "PromptPart",
    "PromptParts",
    "ProviderSpend",
    "RebuildState",
    "ReceivedFrame",
    "RecordedProblem",
    "RecordedThread",
    "RecordingProvenance",
    "ReleaseAnswer",
    "ReleaseChannel",
    "RemovedProjects",
    "RequirementBasis",
    "RequirementEvaluation",
    "RequirementOutcome",
    "ResolvedCapability",
    "ResolvedSource",
    "ResultParts",
    "RetirementReport",
    "ReviewAnswer",
    "RouteCapabilities",
    "RouteOption",
    "RouteOptionListing",
    "RouteUnavailability",
    "RunCounts",
    "RunPermission",
    "SavedStep",
    "SavedWorkflow",
    "SearchHit",
    "ServerHostAccounts",
    "ServerHostRecord",
    "ServerKey",
    "ServerKeyUsers",
    "ServerKeys",
    "ServerToBrowserMessage",
    "SessionTokens",
    "SessionTools",
    "SocketClosed",
    "SourceDraft",
    "SourcedRefusal",
    "SpendProvider",
    "StartRoutes",
    "StepProgressState",
    "StoredHostOffer",
    "StoredUpload",
    "StructuredOutput",
    "Subscribe",
    "SubscribeProject",
    "SwitchOptions",
    "SwitchRefusal",
    "TalkRequest",
    "TextFrame",
    "ThreadBindings",
    "ThreadEntry",
    "ThreadFacts",
    "ThreadImportRequest",
    "ThreadImports",
    "ThreadListing",
    "ThreadMemories",
    "ThreadOverview",
    "ThreadPlacement",
    "ThreadRecord",
    "ThreadSettings",
    "ThreadState",
    "ThreadStepPlan",
    "ThreadViewer",
    "ThreadsModule",
    "ThreadsQuoteAnchoring",
    "ThreadsStepCatalogue",
    "ToolApprovalChoice",
    "ToolApprovalName",
    "ToolApprovalOutcome",
    "ToolCallLine",
    "ToolCallRecord",
    "ToolUploadGrant",
    "ToolUploadTokens",
    "ToolUploads",
    "ToolValueOutput",
    "TurnCapabilityBasis",
    "TurnExecutor",
    "TurnFit",
    "TurnKind",
    "TurnOutcome",
    "TurnProvenance",
    "TurnRecord",
    "TurnRoute",
    "TurnSkill",
    "TurnState",
    "TurnTools",
    "Unsubscribe",
    "UnsubscribeProject",
    "UpdateRequested",
    "ViewerPermissions",
    "WorkflowEventKind",
    "WorkflowPick",
    "WorkflowSaving",
    "WorkspaceChanged",
    "WorkspaceMount",
    "WorkspaceSourceMoved",
    "agent_unavailability",
    "api_route_unavailability",
    "asking_messages",
    "build_server_keys",
    "build_threads_module",
    "check_call_line",
    "correctable_review",
    "count_project_runs",
    "fill_call_line",
    "fork_refusal",
    "found_call_line",
    "is_release_version",
    "may_change",
    "may_confirm",
    "nothing_newer",
    "read_instance_data_draft",
    "rendered_turn_skills",
    "talk_review_after",
    "thread_facts",
    "thread_not_found",
    "thread_viewer",
    "tool_value_digest",
    "workflows_run",
    "write_connector_protocol_schemas",
    "write_thread_live_schemas",
]
