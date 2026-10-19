import type { TFunction } from "i18next";
import type { RouteFit, TurnGap } from "./routeChoices";

/** After a model's name: what it lacks or may lack, or nothing when it fits. */
export function routeFitSuffix(t: TFunction, fit: RouteFit): string {
  return fit.kind === "lacks" ? ` · ${gapsText(t, fit.gaps)}` : "";
}

/** Each capability once: "lacks tools", "image input unknown". */
export function gapsText(t: TFunction, gaps: readonly TurnGap[]): string {
  const seen = new Map(gaps.map((gap) => [gap.capability, gap.known] as const));
  return [...seen]
    .map(([capability, known]) => t(`threads.hosting.fit.${known}`, { capability: t(`threads.hosting.capabilities.${capability}`, { defaultValue: capability }) }))
    .join(", ");
}
