import type { ListedConnector } from "../../../api/connectorsApi";
import type { AgentStatus } from "../../../api/connectorStatus";
import { pcConnectorsOf } from "../setup/setupProgress";

/**
 * One card per provider on the person's PCs (F49, as T3 Code shows its providers): each agent
 * and each API route the connectors reported, whether it works and how to connect it. The
 * names, statuses and models are what the connectors reported (CN-4); nothing is assumed.
 */

/** How a provider stands, best first: a card shows its best PC. */
export type ProviderState = "ready" | "needs_sign_in" | "needs_key" | "not_installed" | "not_working" | "offline";

const STATE_ORDER: readonly ProviderState[] = ["ready", "needs_sign_in", "needs_key", "not_installed", "not_working", "offline"];

export interface ProviderOnPc {
  readonly connectorId: string;
  readonly pcLabel: string;
  readonly state: ProviderState;
  /** Why it does not work there, as the connector says. */
  readonly problem: string | null;
}

export interface ProviderCard {
  /** `agent:<id>` or `api_key:<id>`, as capability facts key routes. */
  readonly key: string;
  readonly kind: "agent" | "api_key";
  readonly routeId: string;
  /** What the agent calls itself, else its ID on the PC. */
  readonly name: string;
  readonly state: ProviderState;
  /** The most models one PC offers through it. */
  readonly models: number;
  readonly pcs: readonly ProviderOnPc[];
  /**
   * Where the person connects it, for an agent not ready on a card that is not ready: each
   * online PC's own page, at its agents (connector.md TA-4, F49), named by PC. The address is
   * the PC's loopback, so it opens only in a browser on that PC; the page asks for sign-in.
   */
  /**
   * Whether a PC that runs its page has it not ready: then the card offers the page's link,
   * `dmw-connector://agents`, which the PC the browser runs on answers (CI-4.8).
   */
  readonly connectable: boolean;
}

const AGENT_STATES: Readonly<Record<AgentStatus, ProviderState>> = {
  ready: "ready",
  not_logged_in: "needs_sign_in",
  not_installed: "not_installed",
  failed: "not_working",
};

interface Sighting {
  readonly card: Pick<ProviderCard, "key" | "kind" | "routeId" | "name">;
  readonly pc: ProviderOnPc;
  readonly models: number;
  readonly hasPage: boolean;
}

function sightingsOf(connector: ListedConnector): Sighting[] {
  const { status } = connector;
  const hasPage = status.online && status.approvalPageUrl !== null;
  const onPc = (state: ProviderState, problem: string | null): ProviderOnPc => ({
    connectorId: connector.connectorId,
    pcLabel: connector.device.label,
    state: status.online || state === "not_installed" ? state : "offline",
    problem,
  });
  return [
    ...status.agents.map((agent) => ({
      card: { key: `agent:${agent.agentId}`, kind: "agent" as const, routeId: agent.agentId, name: agent.title ?? agent.agentId },
      pc: onPc(AGENT_STATES[agent.status], agent.status === "ready" ? null : agent.problem),
      models: agent.models.length,
      hasPage,
    })),
    ...status.apiRoutes.map((route) => {
      const blocked = route.providerState === "invalid_key" || route.providerState === "insufficient_credits";
      const state: ProviderState = !route.keyPresent || blocked ? "needs_key" : route.status === "ready" ? "ready" : "not_working";
      return {
        card: { key: `api_key:${route.routeId}`, kind: "api_key" as const, routeId: route.routeId, name: route.routeId },
        pc: onPc(state, state === "ready" ? null : route.problem),
        models: route.models.length,
        hasPage: false,
      };
    }),
  ];
}

/** The cards for the person's active PC connectors, agents first, each group by name. */
export function providerCardsOf(connectors: readonly ListedConnector[]): ProviderCard[] {
  const byKey = new Map<string, Sighting[]>();
  for (const sighting of pcConnectorsOf(connectors).flatMap(sightingsOf)) {
    byKey.set(sighting.card.key, [...(byKey.get(sighting.card.key) ?? []), sighting]);
  }
  const rank = (state: ProviderState) => STATE_ORDER.indexOf(state);
  const cards = [...byKey.values()].map((sightings): ProviderCard => {
    const best = sightings.reduce((left, right) => (rank(right.pc.state) < rank(left.pc.state) ? right : left));
    return {
      ...best.card,
      state: best.pc.state,
      models: Math.max(...sightings.map((sighting) => sighting.models)),
      pcs: sightings.map((sighting) => sighting.pc),
      connectable: best.pc.state !== "ready" && sightings.some((sighting) => sighting.hasPage && sighting.pc.state !== "ready"),
    };
  });
  return cards.sort((left, right) => (left.kind === right.kind ? left.name.localeCompare(right.name) : left.kind === "agent" ? -1 : 1));
}
