import type { ReadingRound, RoundDocument } from "../../../api/knowledgeData/readingRoundsApi";

/** The round's document of this number, if the person is told of it. */
export const documentOf = (round: ReadingRound, number: number): RoundDocument | undefined =>
  round.documents.find((document) => document.number === number);

/**
 * The documents out of the reading, by number: those nobody reads while somebody reads another, whether taken out in
 * one step or reader by reader. While nobody reads any, the round waits for its readers and none is out.
 */
export function outOfReading(round: ReadingRound): ReadonlySet<number> {
  if (round.annotators.length === 0) return new Set();
  return new Set(round.documents.flatMap(({ number, readers }) => (readers.length === 0 ? [number] : [])));
}

/** The documents a person goes through one after another, by number: a lead all that are read, a reader their own. */
export function documentsToGoThrough(round: ReadingRound, person: string): readonly number[] {
  const out = outOfReading(round);
  const lead = round.leads.includes(person);
  return round.documents.flatMap(({ number, readers, progress }) =>
    progress?.erased !== true && (lead ? !out.has(number) : readers.includes(person)) ? [number] : [],
  );
}
