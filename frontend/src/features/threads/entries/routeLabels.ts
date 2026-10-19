import type { TFunction } from "i18next";
import type { AgentRoute, ApiKeyRoute } from "../../../api/threads/liveMessages";

/** "agent fake, model fake-model-a": the route a turn ran on, as the host chose it. */
export function routeLabel(route: AgentRoute | ApiKeyRoute, t: TFunction): string {
  return route.kind === "agent"
    ? t("threads.turn.agentRoute", { agent: route.agent_id, model: route.model_id ?? t("threads.turn.defaultModel") })
    : t("threads.turn.apiRoute", { route: route.route_id, model: route.model_id });
}
