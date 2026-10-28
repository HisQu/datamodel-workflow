import type { StepPlan } from "../../../api/content/stepPlans";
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

/** Whether a start chooses LLMs at all: only a Workflow with an agent step runs one; tool and person steps run without. */
export function needsRoutes(steps: readonly StepPlan[]): boolean {
  return steps.some((step) => step.runsWith !== null);
}

/** What the start sends: the routes, as the server's `StartRoutes` takes them. */
export function startRoutesOf(draft: StartRouteDraft): { readonly route: TurnRoute; readonly step_routes: Readonly<Record<string, TurnRoute>> } {
  return { route: draft.route, step_routes: draft.stepRoutes };
}

/**
 * Before a choice: the first PC's first usable agent on its default LLM, else its first usable
 * API key's first LLM, as the hosting form preselects. `null` only when no PC offers any route,
 * so nothing could run an agent step without the person.
 */
export function firstDraft(choices: readonly ConnectorOptions[]): StartRouteDraft | null {
  for (const { connector } of choices) {
    const usable = routeChoicesOf(connector).filter((choice) => choice.unavailableBecause === null);
    const agent = usable.find((choice) => choice.kind === "agent");
    const key = usable.find((choice) => choice.kind === "api_key" && choice.models.length > 0);
    const route = agent !== undefined ? routeOf(agent, null) : key === undefined ? null : routeOf(key, key.models[0]?.modelId ?? null);
    if (route !== null) return { connectorId: connector.connectorId, route, stepRoutes: {} };
  }
  return null;
}

/**
 * The Thread's default chosen. A step's own LLM stays, also on another PC: the step's row says
 * when that PC doesn't offer it, and the person chooses again; nothing is dropped unasked.
 */
export function draftWithDefault(draft: StartRouteDraft | null, choice: LlmChoice): StartRouteDraft {
  return { connectorId: choice.connectorId, route: choice.route, stepRoutes: draft?.stepRoutes ?? {} };
}

/** A step's own route, or `null` to take it off so the step runs on the Thread's default. */
export function draftWithStepRoute(draft: StartRouteDraft, stepKey: string, route: TurnRoute | null): StartRouteDraft {
  const { [stepKey]: _replaced, ...others } = draft.stepRoutes;
  return { ...draft, stepRoutes: route === null ? others : { ...others, [stepKey]: route } };
}
