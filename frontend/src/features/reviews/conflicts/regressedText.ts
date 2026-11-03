import type { TFunction } from "i18next";

/** The check kinds whose check ID is fixed and is the kind itself; every other check ID is the checked item's reference. */
const MODEL_CHECKS: ReadonlySet<string> = new Set(["consistency", "unsatisfiable_classes"]);

/**
 * A check that passed at the base and fails now, never by its ID (vocabulary review row 15): an item's check by its
 * item, which the row names before this text; a model check by its kind; else as "a check".
 */
export function regressedText(regression: { readonly checkId: string; readonly hasItem: boolean }, t: TFunction): string {
  if (regression.hasItem) return t("reviews.conflicts.regressedItem");
  if (MODEL_CHECKS.has(regression.checkId)) return t("reviews.conflicts.regressed", { check: t(`reviews.checks.kinds.${regression.checkId}`) });
  return t("reviews.conflicts.regressedUnnamed");
}
