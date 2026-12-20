import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import type { OfferedModel } from "../../../api/connectorStatus";
import { useLoad } from "../../../shared/loading/useLoad";
import type { TurnRoute } from "../hosting/routeChoices";
import { llmLabel } from "../llmChoice/llmOptions";
import { useThreadContext } from "../page/threadPageContext";

/** How long one read of the person's PCs names every route the log shows. */
const NAMES_KEPT_MILLISECONDS = 60_000;

let lastRead: {
  readonly person: string | null;
  readonly at: number;
  readonly connectors: Promise<readonly ListedConnector[]>;
} | null = null;

/** The person's PCs, read once for all the routes a log names at a time; another person reads their own. */
function connectorsNamingRoutes(person: string | null): Promise<readonly ListedConnector[]> {
  if (lastRead === null || lastRead.person !== person || Date.now() - lastRead.at > NAMES_KEPT_MILLISECONDS) {
    const connectors = listConnectors().catch((error: unknown) => {
      lastRead = null;
      throw error;
    });
    lastRead = { person, at: Date.now(), connectors };
  }
  return lastRead.connectors;
}

/** The models a PC reports for the route's agent or API route; `undefined` where it reports neither. */
function reportedModels(route: TurnRoute, connector: ListedConnector): readonly OfferedModel[] | undefined {
  return route.kind === "agent"
    ? connector.status.agents.find((agent) => agent.agentId === route.agent_id)?.models
    : connector.status.apiRoutes.find((api) => api.routeId === route.route_id)?.models;
}

/**
 * The PC that knows the route's names: the one the Run runs on where it names the route's LLM (its
 * default, for a route without one), as the "Runs with" row reads it there; else one that names the
 * LLM; else one that has the agent or API route, the Run's own first.
 */
function reportingConnector(
  route: TurnRoute,
  connectors: readonly ListedConnector[],
  runsOn: string | null,
): ListedConnector | undefined {
  const reporting = connectors.filter((connector) => reportedModels(route, connector) !== undefined);
  const namesLlm = (connector: ListedConnector) =>
    route.model_id === null ||
    reportedModels(route, connector)?.some((model) => model.modelId === route.model_id) === true;
  const own = (connector: ListedConnector) => connector.connectorId === runsOn;
  return (
    reporting.find((connector) => own(connector) && namesLlm(connector)) ??
    reporting.find((connector) => route.model_id !== null && namesLlm(connector)) ??
    reporting.find(own) ??
    reporting[0]
  );
}

/**
 * A route a turn ran on, or a Run runs with, as the "Runs with" row names it (`llmLabel`, P-F):
 * the agent's and the LLM's own names from a PC of the person's that reports them; `null` for none.
 */
export function useRouteName(route: TurnRoute | null): string | null {
  const { t } = useTranslation();
  const { currentUserId, overview } = useThreadContext();
  const load = useCallback(() => connectorsNamingRoutes(currentUserId), [currentUserId]);
  const { state } = useLoad(load);
  if (route === null) return null;
  const runsOn = overview.state === "live" ? overview.attachedConnector : null;
  return llmLabel(route, state.status === "loaded" ? reportingConnector(route, state.value, runsOn) : undefined, t);
}
