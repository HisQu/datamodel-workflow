import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { editViewsOf } from "../../workflows/presentation/resolvePresentation";

/**
 * The control one typed step value is given in, from its types' views (ADR-0032 D8): yes or no,
 * a number, a whole number, `text` (a string: it may take sentences and line breaks, so it wraps,
 * grows and gets its card's full row) or `line` (a type with no view: one line that wraps).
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
