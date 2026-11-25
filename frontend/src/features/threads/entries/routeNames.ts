import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import type { TurnRoute } from "../hosting/routeChoices";
import { llmLabel } from "../llmChoice/llmOptions";

/** How long one read of the person's PCs names every route the log shows. */
const NAMES_KEPT_MILLISECONDS = 60_000;

let lastRead: { readonly at: number; readonly connectors: Promise<readonly ListedConnector[]> } | null = null;

/** The person's PCs, read once for all the routes a log names at a time. */
function connectorsNamingRoutes(): Promise<readonly ListedConnector[]> {
  if (lastRead === null || Date.now() - lastRead.at > NAMES_KEPT_MILLISECONDS) {
    const connectors = listConnectors().catch((error: unknown) => {
      lastRead = null;
      throw error;
    });
    lastRead = { at: Date.now(), connectors };
  }
  return lastRead.connectors;
}

/** The PC that reports the route's agent or API route, which knows their names. */
function reportingConnector(route: TurnRoute, connectors: readonly ListedConnector[]): ListedConnector | undefined {
  return connectors.find((connector) =>
    route.kind === "agent" ? connector.status.agents.some((agent) => agent.agentId === route.agent_id) : connector.status.apiRoutes.some((api) => api.routeId === route.route_id),
  );
}

/**
 * A route a turn ran on, or a Run runs with, as the "Runs with" row names it (`llmLabel`, P-F):
 * the agent's and the LLM's own names from a PC of the person's that reports them; `null` for none.
 */
export function useRouteName(route: TurnRoute | null): string | null {
  const { t } = useTranslation();
  const { state } = useLoad(connectorsNamingRoutes);
  if (route === null) return null;
  return llmLabel(route, state.status === "loaded" ? reportingConnector(route, state.value) : undefined, t);
}
