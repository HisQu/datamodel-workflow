import type { ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import { outOfReading } from "./roundReading";

/** One change to who takes part in a round, or to which documents are read in it. */
export type PeopleEdit =
  | { readonly kind: "addLead" | "removeLead" | "addReader" | "removeReader"; readonly userId: string }
  | { readonly kind: "setReads"; readonly userId: string; readonly document: number; readonly reads: boolean }
  | { readonly kind: "takeOut"; readonly document: number }
  | { readonly kind: "putBack"; readonly document: number };

/**
 * The round's leads and, by document in order, its readers after one edit, as the server takes them whole: a reader
 * added reads every document that is read, one removed reads none; a document taken out is read by nobody, one put
 * back by everyone who reads in the round.
 */
export function roundPeopleChange(
  round: ReadingRound,
  edit: PeopleEdit,
): { leads: readonly string[]; readers: readonly (readonly string[])[] } {
  return { leads: leadsAfter(round.leads, edit), readers: readersAfter(round, edit) };
}

function leadsAfter(leads: readonly string[], edit: PeopleEdit): readonly string[] {
  if (edit.kind === "addLead") return [...leads, edit.userId];
  return edit.kind === "removeLead" ? leads.filter((lead) => lead !== edit.userId) : leads;
}

function readersAfter(round: ReadingRound, edit: PeopleEdit): readonly (readonly string[])[] {
  const now = round.documents.map((document) => document.readers);
  if (edit.kind === "addLead" || edit.kind === "removeLead") return now;
  if (edit.kind === "takeOut" || edit.kind === "putBack") {
    const readers = edit.kind === "takeOut" ? [] : round.annotators;
    return now.map((before, index) => (index === edit.document ? readers : before));
  }
  const out = outOfReading(round);
  return now.map((before, index) => {
    const reads = before.includes(edit.userId);
    const wanted =
      edit.kind === "setReads" && edit.document === index
        ? edit.reads
        : edit.kind === "addReader"
          ? reads || !out.has(index)
          : reads && edit.kind !== "removeReader";
    if (wanted === reads) return before;
    return wanted ? [...before, edit.userId] : before.filter((reader) => reader !== edit.userId);
  });
}
