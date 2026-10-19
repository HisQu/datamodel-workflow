import { enumMembers, type ApiSchema } from "./apiSchema";
import { readArray, readBoolean, readNullableString, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";

/**
 * A connector's presence and its latest capability report (`ConnectorStatusBody`;
 * connector-protocol.md "Pairing", connector.md CN-4): what the host can choose when a
 * Thread goes live on it. Nothing here is secret; API keys are reported as present or not.
 */

export type AgentStatus = ApiSchema<"AgentStatus">;
export type ApiRouteStatus = ApiSchema<"ApiRouteStatus">;

const AGENT_STATUSES = enumMembers<AgentStatus>({ ready: true, not_installed: true, not_logged_in: true, failed: true });
const API_ROUTE_STATUSES = enumMembers<ApiRouteStatus>({ ready: true, failed: true });

export interface OfferedModel {
  readonly modelId: string;
  readonly displayName: string;
}

export interface ReportedAgent {
  readonly agentId: string;
  readonly status: AgentStatus;
  /** What the agent calls itself, if it said. */
  readonly title: string | null;
  readonly models: readonly OfferedModel[];
}

export interface ReportedApiRoute {
  readonly routeId: string;
  readonly status: ApiRouteStatus;
  readonly baseUrlHost: string;
  readonly keyPresent: boolean;
  readonly models: readonly OfferedModel[];
}

export interface ConnectorStatus {
  readonly online: boolean;
  /** ISO 8601: while online, its last message; else when its last connection ended (Q-57). */
  readonly lastSeenAt: string | null;
  /** `null` until the connector sent its first report. */
  readonly reportReceivedAt: string | null;
  readonly agents: readonly ReportedAgent[];
  readonly apiRoutes: readonly ReportedApiRoute[];
  /** Names of the permission profiles on the PC (connector.md CN-8). */
  readonly permissionProfiles: readonly string[];
}

export function decodeConnectorStatus(status: JsonObject): ConnectorStatus {
  const report = status["report"];
  const reported = report === null ? null : readObject(report, "capability report");
  return {
    online: readBoolean(status, "online"),
    lastSeenAt: readNullableString(status, "last_seen_at"),
    reportReceivedAt: readNullableString(status, "report_received_at"),
    agents: reported === null ? [] : readArray(reported["agents"], "agents", (item) => decodeAgent(readObject(item, "agent"))),
    apiRoutes:
      reported === null ? [] : readArray(reported["api_routes"], "API routes", (item) => decodeApiRoute(readObject(item, "API route"))),
    permissionProfiles:
      reported === null
        ? []
        : readArray(reported["permission_profiles"], "permission profiles", (item) => readString(readObject(item, "profile"), "name")),
  };
}

function decodeAgent(agent: JsonObject): ReportedAgent {
  const info = agent["agent_info"];
  const described = info === null ? null : readObject(info, "agent info");
  return {
    agentId: readString(agent, "agent_id"),
    status: readOneOf(agent, "status", AGENT_STATUSES),
    title: described === null ? null : (readNullableString(described, "title") ?? readString(described, "name")),
    models: readModels(agent),
  };
}

function decodeApiRoute(route: JsonObject): ReportedApiRoute {
  return {
    routeId: readString(route, "route_id"),
    status: readOneOf(route, "status", API_ROUTE_STATUSES),
    baseUrlHost: readString(route, "base_url_host"),
    keyPresent: readBoolean(route, "key_present"),
    models: readModels(route),
  };
}

function readModels(owner: JsonObject): readonly OfferedModel[] {
  return readArray(owner["models"], "models", (item) => {
    const model = readObject(item, "model");
    return { modelId: readString(model, "model_id"), displayName: readString(model, "display_name") };
  });
}
