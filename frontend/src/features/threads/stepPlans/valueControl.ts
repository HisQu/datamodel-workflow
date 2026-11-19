import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { editViewsOf } from "../../workflows";

/**
 * The control one typed step value is given in, from its types' views (ADR-0032 D8): yes or no,
 * a number, a whole number, `text` (a string: it may take sentences and line breaks, so it wraps
 * and grows) or `line` (a type with no view: one line that wraps).
 */
export type ValueControl = "checkbox" | "number" | "integer" | "text" | "line";

export function valueControlOf(accepts: readonly DataTypeRef[], lineages: readonly TypeLineage[]): ValueControl {
  const views = editViewsOf(accepts, lineages);
  if (views.has("checkbox")) return "checkbox";
  // A decimal takes any fraction, so it wins over a whole number where both are accepted.
  if (views.has("number")) return "number";
  if (views.has("integer")) return "integer";
  return views.has("text") ? "text" : "line";
}

/** Longer than this, a declared default is prose, not a code or a name: half a card's line at desktop width. */
const SHORT_TEXT = 40;

/**
 * Whether a text input's card takes the full row (19 Nov: short values stay compact, prose gets
 * the room), from what the input declares alone, which typing, prefills and re-plans never change:
 * a short default (a code) keeps the compact card, where its field still grows; no default, or a
 * long or multi-line one, takes the row.
 */
export function textNeedsRow(declaredDefault: unknown): boolean {
  if (declaredDefault === null || declaredDefault === undefined || declaredDefault === "") return true;
  return typeof declaredDefault !== "string" || declaredDefault.length > SHORT_TEXT || /[\r\n]/.test(declaredDefault);
}
