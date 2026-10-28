import type { TurnRoute } from "../hosting/routeChoices";
import { routeChoicesOf, routeOf } from "../hosting/routeChoices";
import type { LlmChoice } from "./LlmPicker";
import type { ConnectorOptions } from "./llmOptions";

/**
 * The LLMs a start chooses before it runs (F106, TR-A2-04): the PC, the Thread's default
 * route on it and agent steps' own. The start sends the routes (`StartThreadBody.routes`) and
 * goes live on the PC, so the first agent step already runs on them.
 */
export interface StartRouteDraft {
  readonly connectorId: string;
  readonly route: TurnRoute;
  readonly stepRoutes: Readonly<Record<string, TurnRoute>>;
}

/** What the start sends: the routes, as the server's `StartRoutes` takes them. */
export function startRoutesOf(draft: StartRouteDraft): { readonly route: TurnRoute; readonly step_routes: Readonly<Record<string, TurnRoute>> } {
  return { route: draft.route, step_routes: draft.stepRoutes };
}

/** Before a choice: the first PC's first usable agent on its default LLM, as the hosting form preselects; `null` without one. */
export function firstDraft(choices: readonly ConnectorOptions[]): StartRouteDraft | null {
  for (const { connector } of choices) {
    const usable = routeChoicesOf(connector).find((choice) => choice.unavailableBecause === null && choice.kind === "agent");
    const route = usable === undefined ? null : routeOf(usable, null);
    if (route !== null) return { connectorId: connector.connectorId, route, stepRoutes: {} };
  }
  return null;
}

/** The Thread's default chosen; a step's own routes stay only on the same PC, where the steps run too. */
export function draftWithDefault(draft: StartRouteDraft | null, choice: LlmChoice): StartRouteDraft {
  const samePc = draft !== null && draft.connectorId === choice.connectorId;
  return { connectorId: choice.connectorId, route: choice.route, stepRoutes: samePc ? draft.stepRoutes : {} };
}

/** A step's own route, or `null` to take it off so the step runs on the Thread's default. */
export function draftWithStepRoute(draft: StartRouteDraft, stepKey: string, route: TurnRoute | null): StartRouteDraft {
  const { [stepKey]: _replaced, ...others } = draft.stepRoutes;
  return { ...draft, stepRoutes: route === null ? others : { ...others, [stepKey]: route } };
}
