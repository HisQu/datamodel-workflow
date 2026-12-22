import type { ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";

/**
 * The documents out of the reading, by index: those nobody reads while somebody reads another, whether taken out in one
 * step or reader by reader. While nobody reads any, the round waits for its readers and none is out.
 */
export function outOfReading(round: ReadingRound): ReadonlySet<number> {
  if (round.annotators.length === 0) return new Set();
  return new Set(round.documents.flatMap((document, index) => (document.readers.length === 0 ? [index] : [])));
}

/** The documents a person goes through one after another, by index: a lead all that are read, a reader their own. */
export function documentsToGoThrough(round: ReadingRound, person: string): readonly number[] {
  const out = outOfReading(round);
  const lead = round.leads.includes(person);
  return round.documents.flatMap((document, index) =>
    round.erased[index] !== true && (lead ? !out.has(index) : document.readers.includes(person)) ? [index] : [],
  );
}
