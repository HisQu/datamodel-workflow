import { OPEN_DOMAIN, type ValueDomain } from "../../../api/content/stepPlans";
import { isLiteralType } from "../../../api/content/processTerms";
import type { TypeLineage } from "../../../api/content/typeLineage";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import { editViewsOf, pickViewsOf } from "../../workflows";

/**
 * The control one typed step value is given in, from its types' views (ADR-0032 D8) and what its
 * tool parameter declares (#230): one of the declared values (`choice`), yes or no, a number, a
 * whole number, `text` (a string: it may take sentences and line breaks, so it wraps and
 * grows), or `line`: one line that wraps, for a reference a picker gives where its picker isn't
 * offered and a type with no view. A structured value (`none`), such as annotations or a list,
 * takes no typed text, so nothing is typed; an earlier step's output fills it.
 */
export type ValueControl = "choice" | "checkbox" | "number" | "integer" | "text" | "line" | "none";

export function valueControlOf(accepts: readonly DataTypeRef[], lineages: readonly TypeLineage[], domain: ValueDomain = OPEN_DOMAIN): ValueControl {
  if (domain.choices.length > 0) return "choice";
  const views = editViewsOf(accepts, lineages);
  if (views.has("checkbox")) return "checkbox";
  // A decimal takes any fraction, so it wins over a whole number where both are accepted.
  if (views.has("number")) return "number";
  if (views.has("integer")) return "integer";
  if (views.has("text")) return "text";
  return pickViewsOf(accepts, lineages).size > 0 || !structured(accepts, lineages) ? "line" : "none";
}

/**
 * Whether no typed text fits a value of these types (#230): each is a list, or its base, as module B gives it, is no
 * literal type (annotations, text units). A type the web app knows nothing of stays a line, for the server to judge.
 */
function structured(accepts: readonly DataTypeRef[], lineages: readonly TypeLineage[]): boolean {
  return accepts.length > 0 && accepts.every((reference) => {
    const base = lineages.find((lineage) => lineage.type === reference.type)?.base ?? null;
    return reference.many || (base !== null && !isLiteralType(base));
  });
}

/**
 * The value a number field forwards for what was typed (#230): a number its control takes, or else the text as
 * typed, which the server refuses as not fitting, so Run says why rather than sending a value rounded here. A
 * whole-number field forwards no fraction.
 */
export function typedNumber(text: string, control: "number" | "integer"): number | string {
  if (text.trim() === "") return text;
  const parsed = Number(text);
  return Number.isFinite(parsed) && (control === "number" || Number.isInteger(parsed)) ? parsed : text;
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
