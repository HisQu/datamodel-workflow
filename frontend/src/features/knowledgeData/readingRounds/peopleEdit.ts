import type { ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";

/** One change a lead makes to who takes part in a round. */
export type PeopleEdit =
  | { readonly kind: "addLead" | "removeLead" | "addReader" | "removeReader"; readonly userId: string }
  | { readonly kind: "setReads"; readonly userId: string; readonly document: number; readonly reads: boolean };

/**
 * The round's leads and, by document in order, its readers after one edit, as the server takes them whole: a reader
 * added reads every document, one removed reads none; the server keeps the rules (a document keeps a reader, a lead
 * is no reader).
 */
export function roundPeopleChange(
  round: ReadingRound,
  edit: PeopleEdit,
): { leads: readonly string[]; readers: readonly (readonly string[])[] } {
  const without = (people: readonly string[]) => people.filter((person) => person !== edit.userId);
  const leads =
    edit.kind === "addLead"
      ? [...round.leads, edit.userId]
      : edit.kind === "removeLead"
        ? without(round.leads)
        : round.leads;
  const readers = round.documents.map((document, index) => {
    const reads = document.readers.includes(edit.userId);
    const wanted =
      edit.kind === "addReader" ||
      (edit.kind === "setReads" && edit.document === index ? edit.reads : reads && edit.kind !== "removeReader");
    return wanted === reads
      ? document.readers
      : wanted
        ? [...document.readers, edit.userId]
        : without(document.readers);
  });
  return { leads, readers };
}
