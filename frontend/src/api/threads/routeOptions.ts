import { enumMembers, type ApiSchema } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import type { AgentRoute, ApiKeyRoute } from "./liveMessages";

/**
 * Which routes of a connector can run a Thread's turns before it goes live (Q-63; route
 * `GET /threads/{t}/route-options`). The server resolves each route against its capability
 * manifest and compares it with what each turn of the Thread's default route requires, by
 * the same rule as when it prepares a turn (T-4). What the manifest does not know stays
 * `unknown` and counts as a gap (Q-45).
 */

export type ModelCapability = ApiSchema<"Capability">;
type GapKnowledge = Exclude<ModelCapability, "yes">;

const GAP_KNOWLEDGE = enumMembers<GapKnowledge>({ no: true, unknown: true });
const ROUTE_KINDS = enumMembers<(AgentRoute | ApiKeyRoute)["kind"]>({ agent: true, api_key: true });

export interface CapabilityGap {
  /** `text`, `reasoning`, `tools`, `skills`, `image_input` or `minimum_context_tokens`. */
  readonly capability: string;
  readonly known: GapKnowledge;
}

export interface TurnFit {
  /** `null` stands for reply turns. */
  readonly stepKey: string | null;
  readonly gaps: readonly CapabilityGap[];
}

export interface RouteOption {
  readonly route: AgentRoute | ApiKeyRoute;
  /** The agent or API route is ready and offers the model. */
  readonly available: boolean;
  readonly unavailableReason: string | null;
  readonly contextTokens: number | null;
  readonly fits: readonly TurnFit[];
  readonly runsEveryTurn: boolean;
}

export function listRouteOptions(threadId: string, connectorId: string, signal?: AbortSignal): Promise<readonly RouteOption[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`/threads/${encodeURIComponent(threadId)}/route-options`, { connector_id: connectorId }),
    signal,
    decodeResponse: (body) => readArray(body, "route options", (item) => decodeRouteOption(readObject(item, "route option"))),
  });
}

function decodeRouteOption(option: JsonObject): RouteOption {
  const capabilities = readObject(option["capabilities"], "capabilities");
  return {
    route: decodeRoute(readObject(option["route"], "route")),
    available: readBoolean(option, "available"),
    unavailableReason: readNullableString(option, "unavailable_reason"),
    contextTokens: readNullableInteger(capabilities, "context_tokens"),
    fits: readArray(option["fits"], "fits", (item) => {
      const fit = readObject(item, "fit");
      return {
        stepKey: readNullableString(fit, "step_key"),
        gaps: readArray(fit["gaps"], "gaps", (gapItem) => {
          const gap = readObject(gapItem, "gap");
          return { capability: readString(gap, "capability"), known: readOneOf(gap, "known", GAP_KNOWLEDGE) };
        }),
      };
    }),
    runsEveryTurn: readBoolean(option, "runs_every_turn"),
  };
}

function decodeRoute(route: JsonObject): AgentRoute | ApiKeyRoute {
  if (readOneOf(route, "kind", ROUTE_KINDS) === "agent") {
    return { kind: "agent", agent_id: readString(route, "agent_id"), model_id: readNullableString(route, "model_id") };
  }
  return { kind: "api_key", route_id: readString(route, "route_id"), model_id: readString(route, "model_id") };
}
