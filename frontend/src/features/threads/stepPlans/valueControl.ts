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

/** Longer than this, an opening text is prose, not a code or a name: half a card's line at desktop width. */
const SHORT_TEXT = 40;

/**
 * Whether a text input's card takes the full row (Sol r1, 19 Nov: short values stay compact, prose
 * gets the room). Decided from the value the card opens with, its declared default or prefill,
 * never from what is typed into it, so the card stays put while someone writes: no value yet
 * (something to write), a long one or one with a line break takes the row; a short code keeps its
 * compact card and its field still grows in it.
 */
export function textNeedsRow(opening: unknown): boolean {
  if (opening === null || opening === undefined || opening === "") return true;
  return typeof opening !== "string" || opening.length > SHORT_TEXT || /[\r\n]/.test(opening);
}
