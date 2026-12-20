import type { ThreadSettings } from "../../../api/threads/liveMessages";
import { optionOf, settingsWithChoice, type TurnRoute } from "../hosting/routeChoices";
import { withoutEffort, type ConnectorOptions } from "./llmOptions";

/**
 * The Thread's settings with `choice` as its default LLM (F106: the LLM is chosen per Run), as
 * the server's options for the chosen PC say what it means for the reply tools; `null` where
 * nothing changes.
 */
export function settingsWithDefaultRoute(
  settings: ThreadSettings,
  choice: { readonly connectorId: string; readonly route: TurnRoute },
  choices: readonly ConnectorOptions[],
): ThreadSettings | null {
  const listing = choices.find((candidate) => candidate.connector.connectorId === choice.connectorId)?.listing;
  const drops = optionOf(listing?.options ?? null, withoutEffort(choice.route))?.dropsDefaultReplyTools ?? false;
  return settingsWithChoice(settings, {
    connectorId: choice.connectorId,
    route: choice.route,
    permissionProfile: settings.permission_profile,
    fallbackRoutes: settings.fallback_routes ?? [],
    dropsDefaultReplyTools: drops,
  });
}

/**
 * The Thread's settings with an agent step's own route (F106): the settings stay the one
 * owner of which LLM a step runs on (`step_routes`, read by the turn runner). `null` takes
 * the step's own choice off, so it runs on the Thread's default again.
 */
export function settingsWithStepRoute(
  settings: ThreadSettings,
  stepKey: string,
  route: TurnRoute | null,
): ThreadSettings {
  return { ...settings, step_routes: withStepRoute(settings.step_routes, stepKey, route) };
}

/** Agent steps' own routes with `stepKey`'s set, or taken off with `null`: the one edit rule for a Thread's settings and a start's draft. */
export function withStepRoute(
  stepRoutes: Readonly<Record<string, TurnRoute>>,
  stepKey: string,
  route: TurnRoute | null,
): Record<string, TurnRoute> {
  const { [stepKey]: _replaced, ...others } = stepRoutes;
  return route === null ? others : { ...others, [stepKey]: route };
}

/** How many steps run on a route of their own, not the Thread's default. */
export function stepsWithOwnRoute(settings: ThreadSettings): number {
  return Object.keys(settings.step_routes).length;
}
