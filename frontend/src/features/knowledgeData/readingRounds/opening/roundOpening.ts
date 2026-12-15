import type { DocumentResult } from "../../../../api/knowledgeData/lensDecoders";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import type { ReadingRound, RoundOpening } from "../../../../api/knowledgeData/readingRoundsApi";

/**
 * What the form that opens a reading round decides, pure: which results a ticked document is read
 * by, what is chosen before the lead chooses, and what still keeps the round from opening.
 */

/** A ticked document: its results once read (`null` while they load), the result chosen per part, the parts left out. */
export interface TickedDocument {
  readonly name: string;
  readonly results: readonly DocumentResult[] | null;
  /** By part: the chosen result; a part not here reads its newest. */
  readonly chosen: ReadonlyMap<string, string>;
  readonly leftOut: ReadonlySet<string>;
}

export const NEWLY_TICKED: Omit<TickedDocument, "name"> = { results: null, chosen: new Map(), leftOut: new Set() };

/** The part a result reads: the segment its agent step was about (`<document>#<path>`), or "" for the whole document. */
export function partOf(result: DocumentResult): string {
  return result.subject?.includes("#") === true ? result.subject : "";
}

/** The results a round can read on a document, by part in the text's order, each part's newest first: instance data, proposed or accepted. */
export function resultsByPart(results: readonly DocumentResult[]): ReadonlyMap<string, readonly DocumentResult[]> {
  const parts = new Map<string, DocumentResult[]>();
  for (const result of results) {
    if (result.kind !== "instance_data" || (result.state !== "proposed" && result.state !== "accepted")) continue;
    parts.set(partOf(result), [...(parts.get(partOf(result)) ?? []), result]);
  }
  return new Map([...parts].sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true })));
}

/** The results a ticked document is read by, one per part not left out: the chosen one, else the newest. */
export function readResults(ticked: TickedDocument): readonly DocumentResult[] {
  return [...resultsByPart(ticked.results ?? [])]
    .filter(([part]) => !ticked.leftOut.has(part))
    .flatMap(([part, results]) => results.filter((result) => result.source === (ticked.chosen.get(part) ?? results[0]?.source)));
}

/** A vita: a document read through several of its parts' results, as one. */
export function isVita(ticked: TickedDocument): boolean {
  return readResults(ticked).length > 1;
}

export interface OpeningChoices {
  readonly title: string;
  readonly documents: ReadonlyMap<string, TickedDocument>;
  readonly readers: ReadonlySet<string>;
  /** Label list versions, `null` until chosen. */
  readonly errorTypes: string | null;
  readonly slotTypes: string | null;
  readonly commentRequiredFor: ReadonlySet<string>;
  readonly blind: boolean;
}

/** What keeps the round from opening, each said at its field. */
export type OpeningBlock = "title" | "documents" | "loading" | "unread" | "readers" | "errorTypes" | "slotTypes";

export function openingBlocks(choices: OpeningChoices): readonly OpeningBlock[] {
  const documents = [...choices.documents.values()];
  const blocks: OpeningBlock[] = [];
  if (choices.title.trim() === "") blocks.push("title");
  if (documents.length === 0) blocks.push("documents");
  if (documents.some((document) => document.results === null)) blocks.push("loading");
  else if (documents.some((document) => readResults(document).length === 0)) blocks.push("unread");
  if (choices.readers.size === 0) blocks.push("readers");
  if (choices.errorTypes === null) blocks.push("errorTypes");
  if (choices.slotTypes === null) blocks.push("slotTypes");
  return blocks;
}

/** The round the choices open; only once `openingBlocks` is empty. */
export function roundOpening(choices: OpeningChoices): RoundOpening {
  if (choices.errorTypes === null || choices.slotTypes === null) throw new Error("A round opens with both lists chosen.");
  return {
    title: choices.title.trim(),
    annotators: [...choices.readers],
    documents: [...choices.documents.values()].map((ticked) => {
      const read = readResults(ticked);
      const sources = read.map((result) => result.source);
      // A vita names its document, the version its parts' results were read on.
      return read.length > 1 ? { sources, document: read[0]?.document ?? "", assembled: true as const } : { sources };
    }),
    errorTypes: choices.errorTypes,
    commentRequiredFor: [...choices.commentRequiredFor],
    slotTypes: choices.slotTypes,
    blind: choices.blind,
  };
}

/** What a new round starts with from the newest round the person leads: its two lists' items and the classes it asked a comment for. */
export function lastRoundChoices(rounds: readonly ReadingRound[], me: string): { readonly errorItem: string; readonly slotItem: string; readonly commentRequiredFor: ReadonlySet<string> } | null {
  const last = rounds.find((round) => round.lead === me);
  if (last === undefined) return null;
  return { errorItem: itemIdOf(last.errorTypes), slotItem: itemIdOf(last.slotTypes), commentRequiredFor: new Set(last.commentRequiredFor) };
}
