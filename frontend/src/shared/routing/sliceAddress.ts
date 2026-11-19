/**
 * The ontology slice a Thread's step selected, as a lens on the Data model (F95): the
 * address names the step's output entry (`?slice=<thread id>.<entry number>`), whose
 * `term_cards` value lists the slice's terms by IRI. A link stays short however large the
 * slice, and says where the slice came from: its Run, which also names the place's project (Q-37).
 */
export const ONTOLOGY_SLICE_PARAMETER = "slice";

export interface SliceAddress {
  readonly threadId: string;
  readonly entry: number;
}

export function formatSliceAddress(address: SliceAddress): string {
  return `${address.threadId}.${String(address.entry)}`;
}

export function parseSliceAddress(text: string | null): SliceAddress | null {
  if (text === null) return null;
  const separator = text.lastIndexOf(".");
  const entry = Number(text.slice(separator + 1));
  return separator <= 0 || !Number.isInteger(entry) || entry < 1 ? null : { threadId: text.slice(0, separator), entry };
}
