import type { AgentRoute, ApiKeyRoute } from "../../../../../api/threads/liveMessages";
import type { TurnRoute } from "../../../hosting/routeChoices";
import { withoutEffort, type ConnectorOptions } from "../../../llmChoice/llmOptions";
import type { StartRouteDraft } from "../../../llmChoice/startRouteDraft";

/** One key per route and model, to compare a route with the routes offered. */
function routeKey(route: AgentRoute | ApiKeyRoute): string {
  return route.kind === "agent"
    ? `agent:${route.agent_id}:${route.model_id ?? ""}`
    : `api:${route.route_id}:${route.model_id}`;
}

/**
 * A batch's first LLM in the one picker (workflows.md, batch runs): among the routes that can run every turn, an
 * API-key route first, as a batch makes many calls and an API key has its own metered quota while a subscription
 * agent shares the person's limits (audit §9.1); else the vetted Run's own; else `otherwise`, automatic hosting's.
 * Agents stay offered in the picker.
 */
export function suggestedBatchDraft(
  choices: readonly ConnectorOptions[],
  vetted: TurnRoute | null,
  otherwise: StartRouteDraft | null,
): StartRouteDraft | null {
  const runnable = choices.flatMap(({ connector, listing }) =>
    listing.options
      .filter((option) => option.available && option.runsEveryTurn)
      .map((option) => ({ connectorId: connector.connectorId, route: option.route })),
  );
  const vettedKey = vetted === null ? null : routeKey(withoutEffort(vetted));
  const chosen =
    runnable.find((choice) => choice.route.kind === "api_key") ??
    runnable.find((choice) => routeKey(choice.route) === vettedKey);
  return chosen === undefined ? otherwise : { connectorId: chosen.connectorId, route: chosen.route, stepRoutes: {} };
}
