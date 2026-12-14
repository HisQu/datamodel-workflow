// Names for the generated protocol types (src/protocol/generated, from the server's
// exported schema). Nothing here defines a message shape; it only gives the generated
// ones explicit names, derives helper types and owns the provider-contact order.
import type * as ToServer from "./generated/connectorToServer.js";
import type * as ToConnector from "./generated/serverToConnector.js";

export type ServerToConnectorMessage = ToConnector.ServerToConnectorMessage;
export type ConnectorToServerMessage = ToServer.ConnectorToServerMessage;

export type ServerMessageType = ServerToConnectorMessage["type"];
export type ConnectorMessageType = ConnectorToServerMessage["type"];

export type ServerMessageOfType<T extends ServerMessageType> = Extract<ServerToConnectorMessage, { type: T }>;
export type ConnectorMessageOfType<T extends ConnectorMessageType> = Extract<ConnectorToServerMessage, { type: T }>;
export type ConnectorPayloadOfType<T extends ConnectorMessageType> = ConnectorMessageOfType<T>["payload"];

export type ProtocolEnvelopeVersion = ToServer.ConnectorToServerMessage["protocol"];
export const protocolEnvelopeVersion: ProtocolEnvelopeVersion = "dmw-connector/1";
export const protocolMajorVersion = 1;
export const webSocketSubprotocol = "dmw-connector.v1";
/**
 * The features this connector lists in `auth.response` (connector-protocol.md "Versioning and
 * features"). Tool runs come as files (`tool_runs/2`): the tool, the server's SDK and request,
 * and inputs as file sets; this connector knows no content kind, value kind or input format.
 */
export const toolRunsFeature = "tool_runs/2";
/** A tool run names the agent turn whose `run_tool` call asked for it (W2-6); its approval follows that turn's mode (TA-3). */
export const toolRunsInTurnFeature = "tool_runs_in_turn/1";
/** Hosted project workspaces and their source mounts (ADR-0022, M3-11). */
export const workspacesFeature = "workspaces/1";
/** Opening the connector's own page on its PC when the person asks in the web app (F85). */
export const pagesFeature = "pages/1";
/** Starting one agent's own sign-in on this PC when the person asks in the web app (F122). */
export const agentSignInFeature = "agent_sign_in/1";
/** Signing one agent out on this PC, or changing its account, when the person asks in the web app (IM-CONNECTORS). */
export const agentSignOutFeature = "agent_sign_out/1";
/** The PC owner's "Use the tested program" in the web app switches one agent to the program this release pins (ADR-0046 D-5). */
export const agentProgramsFeature = "agent_programs/1";
/** Answering a waiting tool version in the web app, relayed by the server (connector.md TA-6). */
export const toolApprovalsFeature = "tool_approvals/1";
/** An idle agent session gives its process slot to a new one and is reported `evicted` (connector.md CN-14). */
export const agentSessionEvictionFeature = "agent_session_eviction/1";
/** A local model a tool names is fetched by its first run and reported as `model_download` progress (vector-search.md V-4). */
export const toolModelProvisioningFeature = "tool_model_provisioning/1";
/** A step's own agent instructions arrive as a `step_instructions` input block; both routes pass it on as turn content, never as a system message (WD-1+3 D-2). */
export const stepInstructionsFeature = "step_instructions/1";
/** A step whose output is instance data writes it into a draft file this connector keeps and reads back for the server (threads.md T-3b). */
export const runBoxesFeature = "run_boxes/1";
/** Each turn runs in the agent's mode of the Run's permission mode (`turn.start` `permission_mode`), and the report lists each agent's offered kinds (connector.md TA-3). */
export const runPermissionModesFeature = "run_permission_modes/1";
/** The owner's Update on the Connectors page reaches this PC's tray, which installs the newer signed release itself (F159). Listed only under a tray (`run --tray`). */
export const updatesFeature = "updates/1";

/** A tool run (`tool_runs/2`) is told apart by its required `run` field. */
export function isToolRunStart(payload: TurnStartPayload): payload is ToolRunStart {
  return "run" in payload;
}

// Server to connector.
export type AuthChallenge = ToConnector.AuthChallenge;
export type ConnectionWelcome = ToConnector.ConnectionWelcome;
export type TurnStart = ToConnector.TurnStart;
export type TurnCancel = ToConnector.TurnCancel;
export type AgentSessionClose = ToConnector.AgentSessionClose;
export type WorkspaceChanged = ToConnector.WorkspaceChanged;
export type WorkspaceMount = ToConnector.WorkspaceMount;
export type WorkspaceSourceMoved = ToConnector.WorkspaceSourceMoved;
/** A part of the connector's own page a request opens it at. */
export type PageSection = ToConnector.PageSection;
export type InputBlock = ToConnector.InputBlock;
export type McpAccess = ToConnector.McpAccess;
export type AgentRoute = ToConnector.AgentRoute;
export type PermissionModeKind = ToConnector.PermissionModeKind;
export type ApiKeyRoute = ToConnector.ApiKeyRoute;
export type AgentSessionMode = ToConnector.AgentSessionMode;
/** A tool run's `turn.start` payload (feature `tool_runs/2`), told apart by its required `run`. */
export type ToolRunStart = ToConnector.ToolRunStart;
/** An agent turn's or a tool run's `turn.start` payload. */
export type TurnStartPayload = ServerMessageOfType<"turn.start">["payload"];
/** Everything one tool run needs, as files and limits; `input_digest` covers it. */
export type ToolRun = ToConnector.ToolRun;
export type FileSetReference = ToConnector.FileSetReference;
export type ToolProvenance = ToConnector.ToolProvenance;
export type ToolLibrary = ToConnector.ToolLibrary;
export type ToolRuntimeKind = ToConnector.ToolRuntimeKind;
/** The PC owner's answer in the web app to one waiting request (TA-6). */
export type ToolApprovalAnswer = ToConnector.ToolApprovalAnswer;

// Connector to server.
export type CapabilityReport = ToServer.CapabilityReport;
/** What came of reading a turn's draft file (`draft.read.answer`). */
export type DraftReadOutcome = ToServer.DraftReadAnswer["outcome"];
export type StepDraft = ToConnector.StepDraft;
export type AgentReport = ToServer.AgentReport;
export type OfferedPermissionMode = ToServer.OfferedPermissionMode;
export type ModelCatalogueReport = ToServer.ModelCatalogueReport;
export type ApiRouteReport = ToServer.ApiRouteReport;
export type ProfileReport = ToServer.ProfileReport;
export type OfferedModel = ToServer.OfferedModel;
export type CapabilityFact = ToServer.CapabilityFact;
export type FactSubject = ToServer.FactSubject;
export type FactSource = ToServer.FactSource;
export type FactValue = ToServer.FactValue;
export type FactProvenance = ToServer.FactProvenance;
export type TurnFinished = ToServer.TurnFinished;
/** An agent turn's or a tool run's `turn.finished` payload. */
export type TurnFinishedPayload = ConnectorPayloadOfType<"turn.finished">;
/** What an agent turn ran with: the user's setup and DMW's layer, by names and digests (agent-profiles.md AP-3). */
export type AgentSetupRecord = ToServer.AgentSetupRecord;
export type DmwSkillRecord = ToServer.DmwSkillRecord;
export type AgentSetupKind = ToServer.AgentSetupKind;
export type PersonalLayerRecord = ToServer.PersonalLayerRecord;
/** A tool run's `turn.finished` payload (`tool_runs/2`): output values without kinds, which are the server's. */
export type ToolRunFinished = ToServer.ToolRunFinished;
export type RunReport = ToServer.RunReport;
/** The runtime that ran a tool, with the SDK it staged by version and digest. */
export type ToolRunRuntimeIdentity = ToServer.ToolRunRuntimeIdentity;
export type ToolRunOutput = ToServer.ToolRunOutput;
/** A workspace file a run read, as `turn.finished` reports it. */
export type ToolInputFileReport = NonNullable<RunReport["input_files"]>[string];
/** The local model an embedding tool loads from the model folder (vector-search.md V-4). */
export type ToolModelIdentity = ToServer.ToolModelIdentity;
export type ToolRunUsage = RunReport["usage"];
export type ProgressEvent = ToServer.Events[number];
export type LocalToolCall = ToServer.LocalToolCall;
export type UsageRecord = ToServer.UsageRecord;
export type UsageTotals = ToServer.UsageTotals;
export type UsageCost = ToServer.UsageCost;
export type StopReason = ToServer.StopReason;
export type ProviderContact = ToServer.ProviderContact;
/** Contact only rises as more is observed during a turn. */
export function higherProviderContact(current: ProviderContact, observed: ProviderContact): ProviderContact {
  const rank: Readonly<Record<ProviderContact, number>> = { none: 0, possible: 1, confirmed: 2 };
  return rank[observed] > rank[current] ? observed : current;
}
export type ToolKind = ToServer.ToolKind;
export type ToolCallStatus = ToServer.ToolCallStatus;
export type PlanEntry = ToServer.PlanEntry;
export type RunningTurnState = ToServer.RunningTurnState;
export type ReportedTurnState = ToServer.ReportedTurnState;
export type CancelAcknowledgement = ToServer.CancelAcknowledgement;
export type AgentSessionClosedReason = ToServer.AgentSessionClosedReason;
export type SessionUse = ToServer.SessionUse;
/** What came of a request to open the connector's page signed in. */
export type PageOpening = ToServer.PageOpening;
/** What came of a request to start an agent's sign-in here. */
export type AgentSignInStart = ToServer.AgentSignInStart;
/** Why an agent's last sign-in or sign-out here failed, as the report carries it (IM-CONNECTORS). */
export type AccountChangeFailure = ToServer.AccountChangeFailure;
/** What came of a request to sign an agent out here, or change its account. */
export type AgentSignOutStart = ToServer.AgentSignOutStart;
/** The web app's request: which agent, sign-out or account change, and whether the person accepted signing out their own login. */
export type AgentSignOutRequest = ToConnector.AgentSignOutRequest;
/** What came of a request that an agent run the tested program. */
export type AgentProgramChoice = ToServer.AgentProgramChoice;
/** The request a tool turn waits on, reported with its `turn.rejected` (TA-6). */
export type PendingToolApproval = ToServer.PendingToolApproval;
/** What the PC owner sees about a tool version before answering, here and in the web app. */
export type ToolApprovalDetails = ToServer.ToolApprovalDetails;
/** What came of an answer relayed from the web app. */
export type ToolApprovalOutcome = ToServer.ToolApprovalOutcome;
export type Problem = ToServer.Problem;
export type ProblemCode = ToServer.Problem["code"];
