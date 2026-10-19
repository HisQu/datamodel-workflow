// Names for the generated protocol types (src/protocol/generated, from the server's
// exported schema). Nothing here defines a message shape; it only gives the generated
// ones explicit names and derives helper types from them.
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

// Server to connector.
export type AuthChallenge = ToConnector.AuthChallenge;
export type ConnectionWelcome = ToConnector.ConnectionWelcome;
export type TurnStart = ToConnector.TurnStart;
export type TurnCancel = ToConnector.TurnCancel;
export type AgentSessionClose = ToConnector.AgentSessionClose;
export type InputBlock = ToConnector.InputBlock;
export type McpAccess = ToConnector.McpAccess;
export type AgentRoute = ToConnector.AgentRoute;
export type ApiKeyRoute = ToConnector.ApiKeyRoute;
export type AgentSessionMode = ToConnector.AgentSessionMode;

// Connector to server.
export type CapabilityReport = ToServer.CapabilityReport;
export type AgentReport = ToServer.AgentReport;
export type ApiRouteReport = ToServer.ApiRouteReport;
export type ProfileReport = ToServer.ProfileReport;
export type OfferedModel = ToServer.OfferedModel;
export type TurnFinished = ToServer.TurnFinished;
export type ProgressEvent = ToServer.Events[number];
export type LocalToolCall = ToServer.LocalToolCall;
export type UsageRecord = ToServer.UsageRecord;
export type UsageTotals = ToServer.UsageTotals;
export type UsageCost = ToServer.UsageCost;
export type StopReason = ToServer.StopReason;
export type ProviderContact = ToServer.ProviderContact;
export type ToolKind = ToServer.ToolKind;
export type ToolCallStatus = ToServer.ToolCallStatus;
export type PlanEntry = ToServer.PlanEntry;
export type RunningTurnState = ToServer.RunningTurnState;
export type ReportedTurnState = ToServer.ReportedTurnState;
export type CancelAcknowledgement = ToServer.CancelAcknowledgement;
export type AgentSessionClosedReason = ToServer.AgentSessionClosedReason;
export type SessionUse = ToServer.SessionUse;
export type Problem = ToServer.Problem;
export type ProblemCode = ToServer.Problem["code"];
