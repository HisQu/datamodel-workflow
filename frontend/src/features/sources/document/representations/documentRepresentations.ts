/**
 * The ways one document's data shows beside its text (document-view.md §1, "One document, several representations"):
 * its statements, an annotation set, or the competency questions linked to it. One shows at a time, chosen with one
 * control; the text stays.
 */
export type Representation = "statements" | "annotations" | "questions";

/** In the order the opening rule prefers them and the control lists them: the one with the most content first. */
export const REPRESENTATIONS: readonly Representation[] = ["statements", "annotations", "questions"];

export function representationOf(value: string | null): Representation | null {
  return REPRESENTATIONS.find((each) => each === value) ?? null;
}

/** What this document has, in the control's order. */
export function availableRepresentations(has: Readonly<Record<Representation, boolean>>): Representation[] {
  return REPRESENTATIONS.filter((each) => has[each]);
}

/**
 * Which representation shows (Johannes, 24 Nov: "text plus the one with the most content (statements if any, else
 * annotations), the rest one click away, your choice remembered"): the one the address names, else the remembered
 * one, each only where this document has it; else statements or annotations, the first available; `null`: the text
 * on its own. Questions open only when chosen. A remembered choice this document lacks is skipped, not forgotten.
 */
export function openingRepresentation(
  available: readonly Representation[],
  addressed: Representation | null,
  remembered: Representation | null,
): Representation | null {
  for (const wanted of [addressed, remembered]) {
    if (wanted !== null && available.includes(wanted)) return wanted;
  }
  return available.find((each) => each !== "questions") ?? null;
}
