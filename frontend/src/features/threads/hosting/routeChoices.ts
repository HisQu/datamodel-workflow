import type { ListedConnector } from "../../../api/connectorsApi";
import type { OfferedModel, ReportedProfile } from "../../../api/connectorStatus";
import type { AgentRoute, ApiKeyRoute, ThreadSettings } from "../../../api/threads/liveMessages";
import type { CapabilityGap, CapabilityValue, RouteOption } from "../../../api/threads/routeOptions";

/**
 * What a host can run a Thread on, from a connector's latest capability report
 * (connector.md CN-4): each agent and API route with its models, and whether it is usable
 * now. Whether a model has what the Thread's turns require comes from the server's route
 * options (Q-63, `routeFitOf`), which apply the same rule as preparing a turn (T-4).
 */
export interface RouteChoice {
  /** Unique within the connector: `agent:<id>` or `api:<id>`. */
  readonly key: string;
  readonly kind: "agent" | "api_key";
  readonly id: string;
  readonly title: string;
  readonly models: readonly OfferedModel[];
  /** `null` when usable; else why not, as a status to word. */
  readonly unavailableBecause: "not_installed" | "not_logged_in" | "failed" | "no_key" | null;
}

export type TurnRoute = AgentRoute | ApiKeyRoute;

export interface HostingChoice {
  readonly connectorId: string;
  readonly route: TurnRoute;
  readonly permissionProfile: string;
  /** Routes a turn may fall back to, in order, when its own has a refused key or no credit (Q-93, Q-96). */
  readonly fallbackRoutes: readonly TurnRoute[];
  /** The route has no tools, so the Thread's default memory tools come off its reply tools (memory.md MEM-3). */
  readonly dropsDefaultReplyTools: boolean;
  /** The host pays for other participants' turns on this server key (only where it allows it; ADR-0023). */
  readonly hostPaysServerKeys: boolean;
}

/** The memory tools a new Thread's reply turns get by default (the server's `MEMORY_REPLY_TOOLS`). */
const DEFAULT_REPLY_TOOLS: readonly string[] = ["search_memories", "read_memories"];

/** Whether the reply tools are still only the defaults: then a route without tools may drop them. */
export function hasOnlyDefaultReplyTools(replyTools: readonly string[]): boolean {
  return replyTools.length > 0 && replyTools.every((tool) => DEFAULT_REPLY_TOOLS.includes(tool));
}

/** The server's limit on fallback routes (`MAXIMUM_FALLBACK_ROUTES`). */
export const MAXIMUM_FALLBACK_ROUTES = 8;

/** The Thread's settings with the host's choice, or `null` when the choice changes none of them. */
export function settingsWithChoice(settings: ThreadSettings, choice: HostingChoice): ThreadSettings | null {
  const fallbackRoutes = [...choice.fallbackRoutes];
  const dropsTools = choice.dropsDefaultReplyTools && hasOnlyDefaultReplyTools(settings.reply_tools.dmw);
  const unchanged =
    !dropsTools &&
    (settings.host_pays_server_keys ?? false) === choice.hostPaysServerKeys &&
    sameRoute(settings.route, choice.route) &&
    settings.permission_profile === choice.permissionProfile &&
    JSON.stringify(settings.fallback_routes ?? []) === JSON.stringify(fallbackRoutes);
  // The generated type spells the server's limit as tuples; `withFallback` keeps within it.
  if (unchanged) return null;
  return {
    ...settings,
    route: choice.route,
    permission_profile: choice.permissionProfile,
    fallback_routes: fallbackRoutes as ThreadSettings["fallback_routes"],
    host_pays_server_keys: choice.hostPaysServerKeys,
    reply_tools: dropsTools ? { ...settings.reply_tools, dmw: [] } : settings.reply_tools,
  };
}

/** Add a fallback at the end, unless it is the Thread's own route, already listed, or the list is full. */
export function withFallback(fallbacks: readonly TurnRoute[], own: TurnRoute | null, added: TurnRoute): readonly TurnRoute[] {
  if (fallbacks.length >= MAXIMUM_FALLBACK_ROUTES || sameRoute(own, added) || fallbacks.some((route) => sameRoute(route, added))) {
    return fallbacks;
  }
  return [...fallbacks, added];
}

/** Move one fallback up (`-1`) or down (`+1`); the order is the order they are tried in. */
export function movedFallback(fallbacks: readonly TurnRoute[], index: number, step: -1 | 1): readonly TurnRoute[] {
  const target = index + step;
  if (index < 0 || index >= fallbacks.length || target < 0 || target >= fallbacks.length) return fallbacks;
  const moved = [...fallbacks];
  const [route] = moved.splice(index, 1);
  if (route !== undefined) moved.splice(target, 0, route);
  return moved;
}

export function onlineConnectors(connectors: readonly ListedConnector[]): ListedConnector[] {
  return connectors.filter((connector) => connector.state === "active" && connector.status.online);
}

export function routeChoicesOf(connector: ListedConnector): RouteChoice[] {
  const agents: RouteChoice[] = connector.status.agents.map((agent) => ({
    key: `agent:${agent.agentId}`,
    kind: "agent",
    id: agent.agentId,
    // Several configured agents may run the same program, so the ID tells them apart.
    title: agent.title === null || agent.title === agent.agentId ? agent.agentId : `${agent.title} (${agent.agentId})`,
    models: agent.models,
    unavailableBecause: agent.status === "ready" ? null : agent.status,
  }));
  const apiRoutes: RouteChoice[] = connector.status.apiRoutes.map((route) => ({
    key: `api:${route.routeId}`,
    kind: "api_key",
    id: route.routeId,
    title: `${route.routeId} (${route.baseUrlHost})`,
    models: route.models,
    // A route without its key is reported as failed too; the missing key is what to fix.
    unavailableBecause: !route.keyPresent ? "no_key" : route.status !== "ready" ? "failed" : null,
  }));
  return [...agents, ...apiRoutes];
}

/** The route to store; an agent may keep its own default model (`null`), an API may not. */
export function routeOf(choice: RouteChoice, modelId: string | null): TurnRoute | null {
  if (choice.kind === "agent") {
    return { kind: "agent", agent_id: choice.id, model_id: modelId };
  }
  return modelId === null ? null : { kind: "api_key", route_id: choice.id, model_id: modelId };
}

export function sameRoute(left: AgentRoute | ApiKeyRoute | null, right: AgentRoute | ApiKeyRoute | null): boolean {
  return JSON.stringify(left) === JSON.stringify(right);
}

/** A capability one kind of turn lacks (`no`) or may lack (`unknown`) on a route. */
export interface TurnGap extends CapabilityGap {
  /** `null` stands for reply turns. */
  readonly stepKey: string | null;
  /** For an unknown capability, the estimate an agent reported, if any (D17). */
  readonly hint?: CapabilityValue | null;
}

/**
 * How a route fits the Thread's turns: `unchecked` before the server's answer or for a
 * route it does not know; `uncertain` when some requirement is only unknown, which warns
 * and does not block (D17); `lacks` when the route is unavailable or a turn lacks a
 * capability, naming each turn's gaps, unknown ones too.
 */
export type RouteFit =
  | { readonly kind: "unchecked" }
  | { readonly kind: "fits" }
  | { readonly kind: "uncertain"; readonly gaps: readonly TurnGap[] }
  | { readonly kind: "lacks"; readonly gaps: readonly TurnGap[] };

/** The server's option for a route, or `undefined` before its answer or for a route it does not know. */
export function optionOf(options: readonly RouteOption[] | null, route: AgentRoute | ApiKeyRoute | null): RouteOption | undefined {
  return route === null ? undefined : options?.find((candidate) => sameRoute(candidate.route, route));
}

/**
 * With `withoutReplyTools`, a missing `tools` capability of reply turns is not a gap: the
 * reply tools are only the defaults and come off with this route.
 */
export function routeFitOf(options: readonly RouteOption[] | null, route: AgentRoute | ApiKeyRoute | null, withoutReplyTools = false): RouteFit {
  const option = optionOf(options, route);
  if (option === undefined) {
    return { kind: "unchecked" };
  }
  const gaps = option.fits.flatMap((fit) =>
    fit.gaps
      .filter((gap) => !(withoutReplyTools && fit.stepKey === null && gap.capability === "tools"))
      .map((gap) => ({ ...gap, stepKey: fit.stepKey, hint: fit.requirements.find((requirement) => requirement.capability === gap.capability)?.hint ?? null })),
  );
  if (!option.available || gaps.some((gap) => gap.known === "no")) {
    return { kind: "lacks", gaps };
  }
  return gaps.length === 0 ? { kind: "fits" } : { kind: "uncertain", gaps };
}

/** Whether reply turns lack `tools` on the route (known to lack or unknown): the case the default memory tools drop in. */
export function replyLacksTools(option: RouteOption | undefined): boolean {
  return option?.fits.some((fit) => fit.stepKey === null && fit.gaps.some((gap) => gap.capability === "tools")) ?? false;
}

/** Whether reviewed tools may read the profile's workspace (Q-81). */
export function opensWorkspaceToTools(profile: ReportedProfile | undefined): boolean {
  return profile !== undefined && profile.itemToolsWorkspace !== "none";
}

/**
 * The permission profile to preselect: the Thread's own if the connector offers it, unless
 * a step asks for a workspace file and it does not open the workspace to tools; then the
 * first profile that does. Without any, the Thread's own or the first offered.
 */
export function suggestedProfile(profiles: readonly ReportedProfile[], current: string, workspaceFileSteps: readonly string[]): string {
  const own = profiles.find((profile) => profile.name === current);
  if (workspaceFileSteps.length > 0 && !opensWorkspaceToTools(own)) {
    const opening = profiles.find(opensWorkspaceToTools);
    if (opening !== undefined) return opening.name;
  }
  return own?.name ?? profiles[0]?.name ?? current;
}
