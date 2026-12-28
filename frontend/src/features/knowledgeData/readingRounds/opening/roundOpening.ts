import type { ExtractionSummary } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import type { DocumentResult } from "../../../../api/knowledgeData/lensDecoders";
import { itemIdOf } from "../../../../api/content/processDefinitions";
import { parseResultKey } from "../../../../shared/references/threadReferences";
import type { DocumentToRead, ReadingRound, RoundOpening } from "../../../../api/knowledgeData/readingRoundsApi";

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
export function partOf(result: Pick<ExtractionSummary, "subject">): string {
  return result.subject?.includes("#") === true ? result.subject : "";
}

/** Whether a round can read the result: instance data, proposed or accepted. */
const readable = (result: ExtractionSummary) =>
  result.kind === "instance_data" && (result.state === "proposed" || result.state === "accepted");

/** The results a round can read on a document, by part in the text's order, each part's newest first. */
export function resultsByPart(results: readonly DocumentResult[]): ReadonlyMap<string, readonly DocumentResult[]> {
  const parts = new Map<string, DocumentResult[]>();
  for (const result of results) {
    if (!readable(result)) continue;
    parts.set(partOf(result), [...(parts.get(partOf(result)) ?? []), result]);
  }
  return new Map([...parts].sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true })));
}

/** The results a ticked document is read by, one per part not left out: the chosen one, else the newest. */
export function readResults(ticked: TickedDocument): readonly DocumentResult[] {
  return [...resultsByPart(ticked.results ?? [])]
    .filter(([part]) => !ticked.leftOut.has(part))
    .flatMap(([part, results]) =>
      results.filter((result) => result.source === (ticked.chosen.get(part) ?? results[0]?.source)),
    );
}

/** Whether a document is read through several of its parts' results, as one. */
export function readFromSeveralParts(ticked: TickedDocument): boolean {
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
export type OpeningBlock = "title" | "documents" | "loading" | "unread" | "errorTypes" | "slotTypes";

export function openingBlocks(choices: OpeningChoices): readonly OpeningBlock[] {
  const blocks: OpeningBlock[] = [];
  if (choices.title.trim() === "") blocks.push("title");
  blocks.push(...documentBlocks(choices.documents));
  if (choices.errorTypes === null) blocks.push("errorTypes");
  if (choices.slotTypes === null) blocks.push("slotTypes");
  return blocks;
}

/** What keeps the ticked documents from being read in a round. */
export function documentBlocks(ticked: ReadonlyMap<string, TickedDocument>) {
  const documents = [...ticked.values()];
  const blocks: ("documents" | "loading" | "unread")[] = [];
  if (documents.length === 0) blocks.push("documents");
  if (documents.some((document) => document.results === null)) blocks.push("loading");
  else if (documents.some((document) => readResults(document).length === 0)) blocks.push("unread");
  return blocks;
}

/** A result as the ticked document reads it: one that covers several documents names that one of them. */
export const readOn =
  (documentId: string) =>
  (result: DocumentResult): DocumentResult => ({
    ...result,
    document: result.documents.find((version) => itemIdOf(version) === documentId) ?? result.document,
  });

/** The ticked documents as a round takes them; only once `documentBlocks` is empty. */
export function documentsToRead(ticked: ReadonlyMap<string, TickedDocument>): readonly DocumentToRead[] {
  return [...ticked.values()].map((document) => {
    const read = readResults(document);
    const named = { sources: read.map((result) => result.source), document: read[0]?.document ?? "" };
    return read.length > 1 ? { ...named, assembled: true as const } : named;
  });
}

/** The ticked documents a round has already with the same results, by name. */
export function alreadyInRound(round: ReadingRound, ticked: ReadonlyMap<string, TickedDocument>): readonly string[] {
  return [...ticked.values()].flatMap((document) => {
    const read = readResults(document);
    const there = round.documents.some(
      (other) =>
        read.length > 0 &&
        other.document === read[0]?.document &&
        other.sources.length === read.length &&
        read.every((result) => other.sources.includes(result.source)),
    );
    return there ? [document.name] : [];
  });
}

/** The round the choices open; only once `openingBlocks` is empty. */
export function roundOpening(choices: OpeningChoices): RoundOpening {
  if (choices.errorTypes === null || choices.slotTypes === null)
    throw new Error("A round opens with both lists chosen.");
  return {
    title: choices.title.trim(),
    annotators: [...choices.readers],
    documents: documentsToRead(choices.documents),
    errorTypes: choices.errorTypes,
    commentRequiredFor: [...choices.commentRequiredFor],
    slotTypes: choices.slotTypes,
    blind: choices.blind,
  };
}

/** What a new round starts with from the newest round the person leads: its two lists' items and the classes it asked a comment for. */
export function lastRoundChoices(
  rounds: readonly ReadingRound[],
  me: string,
): { readonly errorItem: string; readonly slotItem: string; readonly commentRequiredFor: ReadonlySet<string> } | null {
  const last = rounds.find((round) => round.leads.includes(me));
  if (last === undefined) return null;
  return {
    errorItem: itemIdOf(last.errorTypes),
    slotItem: itemIdOf(last.slotTypes),
    commentRequiredFor: new Set(last.commentRequiredFor),
  };
}

/** How many of a list's classes attach to each term, "" for those that attach to none and so apply to anything (the owner, 14 Dec: "each error class can only be at their attached ones, and we have one other that always works"). */
export function classesByKind(terms: ReadonlyMap<string, readonly string[]>): ReadonlyMap<string, number> {
  const kinds = new Map<string, number>();
  for (const attached of terms.values())
    for (const term of attached.length === 0 ? [""] : attached) kinds.set(term, (kinds.get(term) ?? 0) + 1);
  return kinds;
}

/**
 * What the Runs door brings (the owner, 15 Dec: "select stuff via boxes … attached to their runs"): each document the Runs'
 * results read, ticked, each part read by those Runs' newest result there; and the Runs that brought none, by ID.
 */
export function fromRuns(
  runs: readonly string[],
  results: readonly ExtractionSummary[],
): { documents: ReadonlyMap<string, TickedDocument>; without: readonly string[] } {
  const documents = new Map<string, TickedDocument & { readonly chosen: Map<string, string> }>();
  const brought = new Set<string>();
  for (const result of results.filter(readable)) {
    const run = parseResultKey(result.source)?.entry.threadId ?? "";
    if (!runs.includes(run)) continue;
    brought.add(run);
    const documentId = itemIdOf(result.document);
    const ticked = documents.get(documentId) ?? { ...NEWLY_TICKED, name: "", chosen: new Map<string, string>() };
    ticked.chosen.set(partOf(result), result.source); // oldest first, so the newest stays
    documents.set(documentId, ticked);
  }
  return { documents, without: runs.filter((run) => !brought.has(run)) };
}
