import { OPEN_DOMAIN, type ValueDomain } from "../../../api/content/stepPlans";
import { editViewsOf, type TypePresentation } from "../../../api/content/typePresentations";
import type { DataTypeRef } from "../../../api/content/workflowsApi";

/**
 * The control one typed step value is given in, from its types' views as module B names them (ADR-0032 D8) and what its
 * tool parameter declares (#230): one of the declared values (`choice`), yes or no, a number, a
 * whole number, `text` (a string: it may take sentences and line breaks, so it wraps and
 * grows), or `line`: one line that wraps, for a type with no view; an item is picked in the library,
 * never typed (`PlannedValueField`, #230). A list (`none`), such as annotations, takes no typed text,
 * so nothing is typed; an earlier step's output fills it.
 */
export type ValueControl = "choice" | "checkbox" | "number" | "integer" | "text" | "line" | "none";

export function valueControlOf(
  accepts: readonly DataTypeRef[],
  presentations: readonly TypePresentation[],
  domain: ValueDomain = OPEN_DOMAIN,
): ValueControl {
  if (domain.choices.length > 0) return "choice";
  const views = editViewsOf(accepts, presentations);
  if (views.has("checkbox")) return "checkbox";
  // A decimal takes any fraction, so it wins over a whole number where both are accepted.
  if (views.has("number")) return "number";
  if (views.has("integer")) return "integer";
  if (views.has("text")) return "text";
  // A typed text is never a list (#230); one value of a type with no view, a memory's ID or one the web app knows
  // nothing of, stays a line for module B to judge (Sol r3 M1).
  return accepts.length > 0 && accepts.every((reference) => reference.many) ? "none" : "line";
}

/** Digits only, signed: a whole number as typed, which a decimal point or an exponent never is. */
const WHOLE_NUMBER = /^[+-]?\d+$/;

/**
 * The number typed into a number field (#230; review P2-01): `null` for text its control can't take as typed. A
 * whole number is digits only and exactly representable, so "2.5" and "5.0000000000000001" are refused, never
 * rounded to a number they don't say; nothing is forwarded as text for the server to read.
 */
export function typedNumber(text: string, control: "number" | "integer"): number | null {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  const parsed = Number(trimmed);
  if (control === "integer") return WHOLE_NUMBER.test(trimmed) && Number.isSafeInteger(parsed) ? parsed : null;
  return Number.isFinite(parsed) ? parsed : null;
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
