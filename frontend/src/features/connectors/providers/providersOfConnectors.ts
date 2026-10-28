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
  /** The PC is online and runs its own page, where an agent is signed in or set up. */
  readonly hasPage: boolean;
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
   * The online PCs where it needs repair, whatever the card's best state says (OW-05): a
   * sign-in, a set-up or a key. The repair belongs to each of those PCs; the card names them.
   */
  readonly repairOn: readonly ProviderOnPc[];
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
}

function sightingsOf(connector: ListedConnector): Sighting[] {
  const { status } = connector;
  const onPc = (state: ProviderState, problem: string | null, hasPage: boolean): ProviderOnPc => ({
    connectorId: connector.connectorId,
    pcLabel: connector.device.label,
    state: status.online || state === "not_installed" ? state : "offline",
    problem,
    hasPage: hasPage && status.online,
  });
  const pageOnPc = status.approvalPageUrl !== null;
  return [
    ...status.agents.map((agent) => ({
      card: { key: `agent:${agent.agentId}`, kind: "agent" as const, routeId: agent.agentId, name: agent.title ?? agent.agentId },
      pc: onPc(AGENT_STATES[agent.status], agent.status === "ready" ? null : agent.problem, pageOnPc),
      models: agent.models.length,
    })),
    ...status.apiRoutes.map((route) => {
      const blocked = route.providerState === "invalid_key" || route.providerState === "insufficient_credits";
      const state: ProviderState = !route.keyPresent || blocked ? "needs_key" : route.status === "ready" ? "ready" : "not_working";
      return {
        card: { key: `api_key:${route.routeId}`, kind: "api_key" as const, routeId: route.routeId, name: route.routeId },
        pc: onPc(state, state === "ready" ? null : route.problem, false),
        models: route.models.length,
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
      repairOn: sightings.map((sighting) => sighting.pc).filter((pc) => pc.state !== "ready" && pc.state !== "offline"),
    };
  });
  return cards.sort((left, right) => (left.kind === right.kind ? left.name.localeCompare(right.name) : left.kind === "agent" ? -1 : 1));
}
